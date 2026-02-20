"""
Tests for ingest/parser.py and ingest/entity_extractor.py.
"""

from __future__ import annotations

import pytest

from discovery.ingest.entity_extractor import EntityExtractor
from discovery.ingest.parser import HtmlParser


# ---------------------------------------------------------------------------
# HtmlParser
# ---------------------------------------------------------------------------


class TestHtmlParser:
    def setup_method(self) -> None:
        self.parser = HtmlParser()

    def test_empty_html_returns_defaults(self) -> None:
        result = self.parser.parse("")
        assert result["title"] == ""
        assert result["text"] == ""
        assert result["language"] == "en"
        assert result["links"] == []

    def test_extracts_title(self) -> None:
        html = "<html><head><title>Test Page</title></head><body><p>Hello</p></body></html>"
        result = self.parser.parse(html)
        assert result["title"] == "Test Page"

    def test_extracts_body_text(self) -> None:
        html = (
            "<html><body>"
            "<p>The quick brown fox jumps over the lazy dog.</p>"
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert "quick brown fox" in result["text"]

    def test_strips_script_tags(self) -> None:
        html = (
            "<html><body>"
            "<script>alert('xss');</script>"
            "<p>Clean content here.</p>"
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert "alert" not in result["text"]
        assert "Clean content" in result["text"]

    def test_strips_nav_tags(self) -> None:
        html = (
            "<html><body>"
            "<nav><a href='/'>Home</a></nav>"
            "<main><p>The main article content.</p></main>"
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert "Home" not in result["text"]
        assert "main article content" in result["text"]

    def test_strips_footer_tags(self) -> None:
        html = (
            "<html><body>"
            "<p>Article text here.</p>"
            "<footer>© 2024 Company</footer>"
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert "© 2024" not in result["text"]

    def test_extracts_links(self) -> None:
        html = (
            "<html><body>"
            '<a href="https://example.com/page1">Link 1</a>'
            '<a href="https://example.com/page2">Link 2</a>'
            "</body></html>"
        )
        result = self.parser.parse(html, source_url="https://example.com")
        assert "https://example.com/page1" in result["links"]
        assert "https://example.com/page2" in result["links"]

    def test_ignores_javascript_links(self) -> None:
        html = '<html><body><a href="javascript:void(0)">Click</a></body></html>'
        result = self.parser.parse(html)
        assert result["links"] == []

    def test_resolves_relative_links(self) -> None:
        html = '<html><body><a href="/about">About</a></body></html>'
        result = self.parser.parse(html, source_url="https://example.com")
        assert "https://example.com/about" in result["links"]

    def test_extracts_meta_description(self) -> None:
        html = (
            '<html><head>'
            '<meta name="description" content="A great article"/>'
            "</head><body><p>Content</p></body></html>"
        )
        result = self.parser.parse(html)
        assert result["meta"].get("description") == "A great article"

    def test_language_detection_english(self) -> None:
        html = (
            "<html><body>"
            "<p>The quick brown fox is and the lazy dog.</p>"
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert result["language"] == "en"

    def test_language_from_meta(self) -> None:
        html = (
            '<html><head>'
            '<meta name="language" content="fr"/>'
            "</head><body><p>Content</p></body></html>"
        )
        result = self.parser.parse(html)
        assert result["language"] == "fr"

    def test_deduplicates_links(self) -> None:
        html = (
            "<html><body>"
            '<a href="https://example.com">A</a>'
            '<a href="https://example.com">B</a>'
            "</body></html>"
        )
        result = self.parser.parse(html)
        assert result["links"].count("https://example.com") == 1


# ---------------------------------------------------------------------------
# EntityExtractor
# ---------------------------------------------------------------------------


class TestEntityExtractor:
    def setup_method(self) -> None:
        self.extractor = EntityExtractor()

    def test_empty_text_returns_empty(self) -> None:
        result = self.extractor.extract("")
        assert result == []

    def test_whitespace_only_returns_empty(self) -> None:
        result = self.extractor.extract("   \n\t  ")
        assert result == []

    def test_returns_list_of_dicts(self) -> None:
        # This exercises the fallback extractor (spaCy may not be installed).
        text = "Apple Inc launched a new product in San Francisco."
        result = self.extractor.extract(text)
        assert isinstance(result, list)
        for item in result:
            assert "text" in item
            assert "label" in item
            assert "confidence" in item

    def test_confidence_in_valid_range(self) -> None:
        text = "Microsoft and Google announced a partnership in New York."
        result = self.extractor.extract(text)
        for item in result:
            assert 0.0 <= item["confidence"] <= 1.0

    def test_fallback_extracts_title_case(self) -> None:
        # Force fallback by using a non-existent model name.
        extractor = EntityExtractor(model_name="nonexistent_model_xyz")
        text = "John Smith and Jane Doe met in Los Angeles."
        result = extractor.extract(text)
        texts = [e["text"] for e in result]
        # Fallback should find multi-word Title Case phrases.
        assert any("John Smith" in t or "Jane Doe" in t or "Los Angeles" in t for t in texts)

    def test_deduplicates_entities(self) -> None:
        extractor = EntityExtractor(model_name="nonexistent_model_xyz")
        text = "Apple Inc is great. Apple Inc makes great products."
        result = extractor.extract(text)
        texts = [e["text"] for e in result]
        # Should not have duplicates.
        assert len(texts) == len(set(texts))

    def test_taxonomy_field_present(self) -> None:
        extractor = EntityExtractor(model_name="nonexistent_model_xyz")
        text = "Silicon Valley Innovation Group launched today."
        result = extractor.extract(text)
        for item in result:
            assert "taxonomy" in item
