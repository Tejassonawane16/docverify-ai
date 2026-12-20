"""Text extraction from uploaded documents (US-07).

Text PDFs are read with a PDF parser (pypdf). Scans and photos have no text layer,
so they are rendered to images and read with OCR (Tesseract).
"""

import io
from dataclasses import dataclass

from app.config import get_settings

# A PDF page with fewer characters than this is treated as a scan and sent to OCR.
MIN_TEXT_CHARS = 40


class ExtractionError(ValueError):
    pass


@dataclass
class ExtractionResult:
    text: str
    method: str  # "pdf-text", "ocr" or "pdf-text+ocr"
    pages: int

    @property
    def chars(self) -> int:
        return len(self.text.strip())


def _ocr_image(image) -> str:
    import pytesseract

    settings = get_settings()
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    return pytesseract.image_to_string(image, lang=settings.ocr_languages)


def _extract_pdf(data: bytes) -> ExtractionResult:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        texts = [(page.extract_text() or "") for page in reader.pages]
    except Exception as exc:  # noqa: BLE001 - pypdf raises many exception types
        raise ExtractionError(f"Could not read PDF: {exc}") from exc

    methods = set()
    scanned = [i for i, t in enumerate(texts) if len(t.strip()) < MIN_TEXT_CHARS]
    if len(scanned) < len(texts):
        methods.add("pdf-text")
    if scanned:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(data)
        for i in scanned:
            image = pdf[i].render(scale=300 / 72).to_pil()  # 300 dpi gives good OCR quality
            texts[i] = _ocr_image(image)
        methods.add("ocr")
    return ExtractionResult(
        text="\n\n".join(texts), method="+".join(sorted(methods)), pages=len(texts)
    )


def _extract_image(data: bytes) -> ExtractionResult:
    from PIL import Image

    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Could not read image: {exc}") from exc
    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    return ExtractionResult(text=_ocr_image(image), method="ocr", pages=1)


def extract_text(data: bytes, content_type: str) -> ExtractionResult:
    if content_type == "application/pdf" or data.startswith(b"%PDF"):
        return _extract_pdf(data)
    if content_type in ("image/png", "image/jpeg") or data[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0"):
        return _extract_image(data)
    raise ExtractionError(f"Unsupported content type: {content_type}")
