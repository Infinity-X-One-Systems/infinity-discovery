"""
Google Workspace connector for:
- Uploading reports to Google Drive
- Creating Google Docs from reports
- Reading Google Calendar events for scheduling
- Sending reports to Google Workspace

Requires: GOOGLE_SERVICE_ACCOUNT_JSON or GOOGLE_OAUTH_CREDENTIALS env var.
Gracefully degrades if credentials not available.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

_DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/calendar.readonly",
]


def _load_credentials() -> Any | None:
    """
    Attempt to load Google credentials from environment.

    Tries ``GOOGLE_SERVICE_ACCOUNT_JSON`` (JSON string or file path),
    then ``GOOGLE_OAUTH_CREDENTIALS``.  Returns a
    ``google.oauth2.credentials.Credentials``-like object or ``None``.
    """
    try:
        from google.oauth2 import service_account  # type: ignore[import]
        from google.auth.transport.requests import Request  # type: ignore[import]
    except ImportError:
        log.warning("google_workspace.import_error", detail="google-auth not installed")
        return None

    sa_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if sa_json:
        try:
            if Path(sa_json).is_file():
                info = json.loads(Path(sa_json).read_text())
            else:
                info = json.loads(sa_json)
            creds = service_account.Credentials.from_service_account_info(
                info, scopes=_DRIVE_SCOPES
            )
            log.info("google_workspace.credentials_loaded", method="service_account")
            return creds
        except Exception as exc:
            log.warning("google_workspace.credential_error", error=str(exc))

    oauth_json = os.getenv("GOOGLE_OAUTH_CREDENTIALS", "")
    if oauth_json:
        try:
            from google.oauth2.credentials import Credentials  # type: ignore[import]

            info = json.loads(oauth_json)
            creds = Credentials.from_authorized_user_info(info, scopes=_DRIVE_SCOPES)
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
            log.info("google_workspace.credentials_loaded", method="oauth")
            return creds
        except Exception as exc:
            log.warning("google_workspace.credential_error", error=str(exc))

    return None


class GoogleWorkspaceConnector:
    """
    Google Workspace connector.

    All methods return ``None`` and log a warning when credentials are
    unavailable, so the rest of the system can operate without Google
    access configured.
    """

    def __init__(self) -> None:
        self._creds = _load_credentials()
        self.available: bool = self._creds is not None

        if not self.available:
            log.warning(
                "google_workspace.unavailable",
                detail="Set GOOGLE_SERVICE_ACCOUNT_JSON or GOOGLE_OAUTH_CREDENTIALS to enable",
            )

    # ------------------------------------------------------------------
    # Drive
    # ------------------------------------------------------------------

    async def upload_to_drive(
        self,
        file_path: str | Path,
        folder_id: str | None = None,
        mime_type: str = "text/markdown",
    ) -> dict | None:
        """
        Upload a local file to Google Drive.

        Returns ``{"id": ..., "webViewLink": ...}`` or ``None``.
        """
        if not self.available:
            log.warning("google_workspace.upload_skipped", reason="no credentials")
            return None
        try:
            from googleapiclient.discovery import build  # type: ignore[import]
            from googleapiclient.http import MediaFileUpload  # type: ignore[import]

            file_path = Path(file_path)
            service = build("drive", "v3", credentials=self._creds)
            metadata: dict[str, Any] = {"name": file_path.name}
            if folder_id:
                metadata["parents"] = [folder_id]
            media = MediaFileUpload(str(file_path), mimetype=mime_type, resumable=True)
            created = (
                service.files()
                .create(body=metadata, media_body=media, fields="id,webViewLink")
                .execute()
            )
            log.info(
                "google_workspace.uploaded",
                file=file_path.name,
                drive_id=created.get("id"),
            )
            return {"id": created.get("id"), "webViewLink": created.get("webViewLink")}
        except Exception as exc:
            log.error("google_workspace.upload_error", error=str(exc))
            return None

    # ------------------------------------------------------------------
    # Docs
    # ------------------------------------------------------------------

    async def create_doc(
        self,
        title: str,
        content: str,
        folder_id: str | None = None,
    ) -> dict | None:
        """
        Create a Google Doc with *title* and plain-text *content*.

        Returns ``{"id": ..., "webViewLink": ...}`` or ``None``.
        """
        if not self.available:
            log.warning("google_workspace.create_doc_skipped", reason="no credentials")
            return None
        try:
            from googleapiclient.discovery import build  # type: ignore[import]

            drive_svc = build("drive", "v3", credentials=self._creds)
            docs_svc = build("docs", "v1", credentials=self._creds)

            # Create empty doc
            doc_meta: dict[str, Any] = {
                "name": title,
                "mimeType": "application/vnd.google-apps.document",
            }
            if folder_id:
                doc_meta["parents"] = [folder_id]
            created = drive_svc.files().create(body=doc_meta, fields="id").execute()
            doc_id = created["id"]

            # Insert content
            docs_svc.documents().batchUpdate(
                documentId=doc_id,
                body={
                    "requests": [
                        {"insertText": {"location": {"index": 1}, "text": content}}
                    ]
                },
            ).execute()

            link = f"https://docs.google.com/document/d/{doc_id}/edit"
            log.info("google_workspace.doc_created", doc_id=doc_id, title=title)
            return {"id": doc_id, "webViewLink": link}
        except Exception as exc:
            log.error("google_workspace.create_doc_error", error=str(exc))
            return None

    # ------------------------------------------------------------------
    # Calendar
    # ------------------------------------------------------------------

    async def list_calendar_events(
        self,
        calendar_id: str,
        max_results: int = 10,
    ) -> list[dict]:
        """
        List upcoming Google Calendar events.

        Returns a list of dicts with keys: ``summary``, ``start``, ``end``,
        ``description``, ``id``.
        """
        if not self.available:
            log.warning("google_workspace.calendar_skipped", reason="no credentials")
            return []
        try:
            from datetime import datetime, timezone

            from googleapiclient.discovery import build  # type: ignore[import]

            service = build("calendar", "v3", credentials=self._creds)
            now = datetime.now(timezone.utc).isoformat()
            events_result = (
                service.events()
                .list(
                    calendarId=calendar_id,
                    timeMin=now,
                    maxResults=max_results,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            items = events_result.get("items", [])
            return [
                {
                    "id": e.get("id", ""),
                    "summary": e.get("summary", ""),
                    "start": e.get("start", {}).get("dateTime") or e.get("start", {}).get("date"),
                    "end": e.get("end", {}).get("dateTime") or e.get("end", {}).get("date"),
                    "description": e.get("description", ""),
                }
                for e in items
            ]
        except Exception as exc:
            log.error("google_workspace.calendar_error", error=str(exc))
            return []

    # ------------------------------------------------------------------
    # Full send pipeline
    # ------------------------------------------------------------------

    async def send_report(
        self,
        report_path: str | Path,
        title: str,
        destination_folder_id: str | None = None,
    ) -> dict:
        """
        Full send pipeline: upload file to Drive and create a Google Doc.

        Returns a dict with ``drive_file``, ``google_doc``, and ``available``.
        """
        if not self.available:
            log.warning("google_workspace.send_skipped", reason="no credentials")
            return {"available": False, "drive_file": None, "google_doc": None}

        report_path = Path(report_path)
        drive_result = await self.upload_to_drive(
            report_path,
            folder_id=destination_folder_id,
        )

        content = ""
        if report_path.exists():
            content = report_path.read_text(encoding="utf-8", errors="replace")

        doc_result = await self.create_doc(
            title=title,
            content=content,
            folder_id=destination_folder_id,
        )

        return {
            "available": True,
            "drive_file": drive_result,
            "google_doc": doc_result,
        }
