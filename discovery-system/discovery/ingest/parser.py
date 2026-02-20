"""
HtmlParser — HTML normalisation and clean text extraction.

Uses BeautifulSoup with lxml for robust parsing, strips boilerplate
(nav, footer, ads), and performs basic language detection.
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup, Comment, Tag

from discovery.logger import get_logger

log = get_logger(__name__)

# Tags whose entire subtree should be removed (boilerplate).
_STRIP_TAGS = frozenset(
    [
        "script",
        "style",
        "noscript",
        "nav",
        "footer",
        "header",
        "aside",
        "form",
        "iframe",
        "svg",
        "canvas",
        "ads",
        "advertisement",
    ]
)

# CSS class / id substrings that indicate ad/nav boilerplate.
_BOILERPLATE_PATTERNS = re.compile(
    r"(nav|sidebar|footer|header|cookie|banner|advertisement|"
    r"promo|popup|modal|overlay|menu|breadcrumb)",
    re.IGNORECASE,
)


class HtmlParser:
    """
    Normalises raw HTML into clean, structured text.

    Methods
    -------
    parse(html, source_url):
        Parse *html* and return a dict with ``title``, ``text``,
        ``language``, ``links``, ``meta``.
    """

    def parse(self, html: str, source_url: str = "") -> dict[str, Any]:
        """
        Parse *html* and extract clean text and metadata.

        Parameters
        ----------
        html:
            Raw HTML string.
        source_url:
            The originating URL (used for resolving relative links).

        Returns
        -------
        dict
            ``title`` (str), ``text`` (str), ``language`` (str),
            ``links`` (list[str]), ``meta`` (dict).
        """
        if not html or not html.strip():
            return {"title": "", "text": "", "language": "en", "links": [], "meta": {}}

        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            soup = BeautifulSoup(html, "html.parser")

        # Remove boilerplate tags.
        self._remove_boilerplate(soup)

        title = self._extract_title(soup)
        meta = self._extract_meta(soup)
        links = self._extract_links(soup, source_url)
        text = self._extract_text(soup)
        language = self._detect_language(text, meta)

        log.debug(
            "html_parser.parsed",
            source_url=source_url,
            title=title[:80] if title else "",
            text_length=len(text),
            language=language,
        )

        return {
            "title": title,
            "text": text,
            "language": language,
            "links": links,
            "meta": meta,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _remove_boilerplate(soup: BeautifulSoup) -> None:
        """Remove script/style/nav/footer tags and HTML comments."""
        # Remove by tag name.
        for tag_name in _STRIP_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()

        # Remove HTML comments.
        for comment in soup.find_all(string=lambda t: isinstance(t, Comment)):
            comment.extract()

        # Remove elements whose class/id suggests boilerplate.
        for tag in soup.find_all(True):
            if not isinstance(tag, Tag):
                continue
            class_str = " ".join(tag.get("class") or [])
            id_str = tag.get("id") or ""
            if _BOILERPLATE_PATTERNS.search(class_str) or _BOILERPLATE_PATTERNS.search(
                id_str
            ):
                tag.decompose()

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        """Extract the page title."""
        tag = soup.find("title")
        if tag and tag.string:
            return tag.string.strip()
        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)
        return ""

    @staticmethod
    def _extract_meta(soup: BeautifulSoup) -> dict[str, str]:
        """Extract common <meta> tags."""
        meta: dict[str, str] = {}
        for tag in soup.find_all("meta"):
            name = tag.get("name") or tag.get("property") or ""
            content = tag.get("content") or ""
            if name and content:
                meta[name.lower()] = content
        return meta

    @staticmethod
    def _extract_links(soup: BeautifulSoup, source_url: str) -> list[str]:
        """Extract absolute href URLs from anchor tags."""
        from urllib.parse import urljoin, urlparse

        links: list[str] = []
        for a_tag in soup.find_all("a", href=True):
            href: str = a_tag["href"].strip()
            if href.startswith(("javascript:", "mailto:", "#")):
                continue
            if not href.startswith("http"):
                if source_url:
                    href = urljoin(source_url, href)
                else:
                    continue
            parsed = urlparse(href)
            if parsed.scheme in {"http", "https"}:
                links.append(href)
        return list(dict.fromkeys(links))  # deduplicate, preserve order

    @staticmethod
    def _extract_text(soup: BeautifulSoup) -> str:
        """Extract clean plain text from the parsed body."""
        body = soup.find("body") or soup
        raw_text = body.get_text(separator=" ", strip=True)
        # Collapse whitespace.
        text = re.sub(r"\s{2,}", " ", raw_text).strip()
        return text

    @staticmethod
    def _detect_language(text: str, meta: dict[str, str]) -> str:
        """
        Detect document language.

        Uses the ``og:locale`` / ``language`` meta tag first, then falls
        back to a simple heuristic (common English stop-words).
        """
        for key in ("og:locale", "language", "lang"):
            val = meta.get(key, "")
            if val:
                return val.lower()[:2]

        # Heuristic: count English stop-words.
        sample = text[:500].lower()
        en_words = {"the", "is", "and", "of", "in", "to", "a", "an", "that", "it"}
        word_set = set(re.findall(r"\b\w+\b", sample))
        if len(en_words & word_set) >= 3:
            return "en"

        return "unknown"
