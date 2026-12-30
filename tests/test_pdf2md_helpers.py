"""Tests for pdf2md_helpers: atomic writes, deduplication, and page-marker stripping."""
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pdf2md_helpers


class AtomicWriteTests(unittest.TestCase):
    def test_replaces_existing_file_without_leaving_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "doc.md"
            target.write_text("raw ocr <br> junk", encoding="utf-8")
            pdf2md_helpers.atomic_write_text(target, "# Clean Title\n\nBody text.\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "# Clean Title\n\nBody text.\n")
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["doc.md"])


class PageMarkerTests(unittest.TestCase):
    def test_strip_page_markers_removes_all_comments(self):
        raw = "<!-- page-1 -->\n# Heading\n\nBody.\n\n<!-- page-2 -->\nMore text.\n"
        self.assertEqual(
            pdf2md_helpers.strip_page_markers(raw),
            "# Heading\n\nBody.\n\nMore text.\n",
        )

    def test_insert_page_images_strips_markers_even_when_empty(self):
        raw = "<!-- page-1 -->\nParagraph one.\n\n<!-- page-2 -->\nParagraph two.\n"
        self.assertEqual(
            pdf2md_helpers.insert_page_images(raw, {}),
            "Paragraph one.\n\nParagraph two.\n",
        )

    def test_insert_page_images_places_each_image_after_its_page(self):
        raw = "<!-- page-1 -->\nFirst page.\n\n<!-- page-2 -->\nSecond page.\n"
        out = pdf2md_helpers.insert_page_images(raw, {1: ["![fig1](fig1.png)"]})
        self.assertNotIn("<!-- page-", out)
        self.assertLess(out.index("First page."), out.index("![fig1](fig1.png)"))
        self.assertLess(out.index("![fig1](fig1.png)"), out.index("Second page."))


class DuplicateTextDetectionTests(unittest.TestCase):
    def test_detects_reformatted_duplicate_from_text_screenshot(self):
        existing = (
            "## Release Plan\n\n"
            "**Core engine: done.** The service already handles requests cleanly, including:\n"
            "- multiple independent peers that must agree;\n"
            "- records kept across restarts;\n"
            "- tests against a real local node.\n"
        )
        candidate = (
            "- Release Plan\n\n"
            "  **Core engine: done.** The service already handles requests cleanly, including:\n"
            "  - multiple independent peers that must agree;\n"
            "  - records kept across restarts;\n"
            "  - tests against a real local node.\n"
            "* Waiting for background tasks\n"
        )
        self.assertTrue(pdf2md_helpers.is_duplicate_text(candidate, existing))

    def test_keeps_genuinely_new_table_content(self):
        existing = "## Quarterly Overview\n\nRevenue grew steadily across all regions this quarter.\n"
        candidate = (
            "| Region | Q1 | Q2 | Q3 |\n"
            "| --- | --- | --- | --- |\n"
            "| North America | 120 | 145 | 162 |\n"
            "| Europe | 85 | 92 | 110 |\n"
            "| Asia Pacific | 64 | 78 | 95 |\n"
        )
        self.assertFalse(pdf2md_helpers.is_duplicate_text(candidate, existing))


class CleanupChunkingTests(unittest.TestCase):
    def test_strips_picture_text_comments_and_br_tags(self):
        raw = "<!-- Start of picture text -->\nLine one.<br>Line two.<br/>Line three.\n<!-- End of picture text -->"
        self.assertEqual(
            pdf2md_helpers.strip_picture_text_markup(raw).strip(),
            "Line one.\nLine two.\nLine three.",
        )

    def test_splits_by_page_and_caps_oversized_pages(self):
        p1 = "Paragraph A " * 12 + "\n\n" + "Paragraph B " * 12
        p2 = "Page two body."
        raw = f"<!-- page-1 -->\n{p1}\n-----\n<!-- page-2 -->\n{p2}"
        chunks = pdf2md_helpers.split_cleanup_chunks(raw, max_chars=200)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[0][0], "<!-- page-1 -->")
        self.assertEqual(chunks[1][0], "")
        self.assertEqual(chunks[2][0], "<!-- page-2 -->")
        self.assertIn("Paragraph A", chunks[0][1])
        self.assertIn("Paragraph B", chunks[1][1])
        self.assertIn("Page two body.", chunks[2][1])

    def test_accept_cleaned_chunk_rejects_lossy_rewrite(self):
        raw = " ".join(f"word{i}" for i in range(40))
        too_short = " ".join(f"word{i}" for i in range(10))
        good = "# Heading\n\n" + " ".join(f"word{i}" for i in range(38))
        self.assertEqual(pdf2md_helpers.accept_cleaned_chunk(raw, too_short), raw)
        self.assertEqual(pdf2md_helpers.accept_cleaned_chunk(raw, ""), raw)
        self.assertEqual(pdf2md_helpers.accept_cleaned_chunk(raw, good), good)


if __name__ == "__main__":
    unittest.main()
