"""Tests for Convert PDF to MD.workflow and pdf2md."""
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DOC = REPO_ROOT / "Convert PDF to MD.workflow" / "Contents" / "document.wflow"


class ConvertPdfToMdWorkflowTests(unittest.TestCase):
    def _command_string(self):
        with open(WORKFLOW_DOC, "rb") as f:
            doc = plistlib.load(f)
        return doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]

    def test_passes_pdf_path_as_argv_not_interpolated_in_python(self):
        cmd = self._command_string()
        self.assertNotIn("pymupdf.open('$f')", cmd)
        self.assertIn("pymupdf.open(sys.argv[1])", cmd)
        self.assertIn("/tmp/pdf2md-error.log", cmd)
        self.assertIn('if pdf2md "$f"', cmd)

    def test_pdf2md_avoids_external_mv_and_ls_on_output_file(self):
        """External /bin/mv and /bin/ls fail with EPERM in TCC-protected Downloads under Shortcuts."""
        script = (REPO_ROOT / "pdf2md").read_text(encoding="utf-8")
        self.assertNotIn('mv "$CLEANUP_TMP" "$OUTPUT_FILE"', script)
        self.assertNotIn('ls -lh "$OUTPUT_FILE"', script)
        self.assertIn("atomic_write_text(output_file, cleaned)", script)

    def test_page_count_handles_apostrophe_in_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "Zooko's Report.pdf"
            doc = pymupdf.open()
            doc.new_page()
            doc.new_page()
            doc.save(str(pdf_path))
            doc.close()

            result = subprocess.run(
                [sys.executable, "-c", "import sys, pymupdf; print(len(pymupdf.open(sys.argv[1])))", str(pdf_path)],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(result.stdout.strip(), "2")


if __name__ == "__main__":
    unittest.main()
