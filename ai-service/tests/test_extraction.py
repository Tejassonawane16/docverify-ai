import shutil

import pytest

from app.extraction import ExtractionError, extract_text
from tests.conftest import sample


def test_text_pdf_is_parsed_without_ocr():
    result = extract_text(sample("ielts_valid.pdf"), "application/pdf")
    assert result.method == "pdf-text"
    assert "Overall band score: 7.0" in result.text


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract OCR is not installed")
def test_scanned_image_is_read_with_ocr():
    result = extract_text(sample("passport_scan.png"), "image/png")
    assert result.method == "ocr"
    assert "1234567" in result.text  # OCR may read the letter Z as the digit 2
    assert "Arjun Sanjay Mehta" in result.text


def test_broken_file_raises():
    with pytest.raises(ExtractionError):
        extract_text(b"%PDF-1.4 broken", "application/pdf")
