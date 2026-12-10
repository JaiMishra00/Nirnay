import pymupdf

from app.models.schemas import ModelError


MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 20
MAX_PDF_CHARACTERS = 60_000


def extract_pdf_pages(content: bytes) -> dict[int, str]:
    if len(content) > MAX_PDF_BYTES:
        raise ModelError(413, "pdf_too_large", "Choose a PDF up to 10 MB.")
    if not content.lstrip().startswith(b"%PDF-"):
        raise ModelError(422, "invalid_pdf", "Choose a valid text-based PDF.")

    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass or document.is_encrypted or document.metadata.get("encryption"):
                raise ModelError(422, "encrypted_pdf", "Choose an unencrypted PDF.")
            if document.page_count > MAX_PDF_PAGES:
                raise ModelError(422, "pdf_too_many_pages", "Choose a PDF with at most 20 pages.")
            pages = {}
            total = 0
            for page in document:
                text = page.get_text().strip()
                total += len(text)
                if total > MAX_PDF_CHARACTERS:
                    raise ModelError(
                        422, "pdf_too_much_text", f"Choose a PDF with up to {MAX_PDF_CHARACTERS:,} extracted characters."
                    )
                if text:
                    pages[page.number + 1] = text
    except (RuntimeError, ValueError, AttributeError):
        raise ModelError(422, "invalid_pdf", "The PDF could not be read.") from None

    if not pages:
        raise ModelError(422, "pdf_no_text", "This PDF has no extractable text. Choose a text-based PDF.")
    return pages
