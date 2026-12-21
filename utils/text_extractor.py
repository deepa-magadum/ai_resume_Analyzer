"""Secure validation and text extraction for PDF and DOCX resumes."""

from pathlib import Path
from pypdf import PdfReader
from docx import Document


ALLOWED_EXTENSIONS = {"pdf", "docx"}

# File magic bytes to verify actual file format (prevents spoofed extensions)
PDF_MAGIC = b"%PDF"
DOCX_MAGIC = b"PK\x03\x04"


def is_allowed_extension(filename: str) -> bool:
    """Check if filename has an allowed extension (.pdf or .docx)."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def get_file_extension(filename: str) -> str:
    """Return lowercase extension without leading dot."""
    return filename.rsplit(".", 1)[1].lower() if "." in filename else ""


def validate_magic_bytes(file_path: str, expected_ext: str) -> bool:
    """Verify the first bytes of the uploaded file match its claimed format."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(8)
    except OSError:
        return False

    if expected_ext == "pdf":
        return header.startswith(PDF_MAGIC)
    if expected_ext == "docx":
        return header.startswith(DOCX_MAGIC)
    return False


def _clean_text(text: str) -> str:
    """Normalize whitespace and strip null bytes from extracted text."""
    if not text:
        return ""
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines = []
    for line in text.split("\n"):
        stripped = " ".join(line.split())
        if stripped:
            cleaned_lines.append(stripped)
    return "\n".join(cleaned_lines)


def extract_text_from_pdf(file_path: str) -> str:
    """Extract readable text from all pages of a PDF file."""
    reader = PdfReader(file_path)
    pages_text = []
    for page in reader.pages:
        try:
            content = page.extract_text() or ""
        except Exception:
            content = ""
        if content.strip():
            pages_text.append(content)
    return _clean_text("\n".join(pages_text))


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from paragraphs and tables inside a DOCX file."""
    doc = Document(file_path)
    chunks = []

    for para in doc.paragraphs:
        if para.text and para.text.strip():
            chunks.append(para.text)

    # Many resume templates store contact info or skills inside tables
    for table in doc.tables:
        for row in table.rows:
            row_values = []
            for cell in row.cells:
                cell_text = " ".join(cell.text.split())
                if cell_text and cell_text not in row_values:
                    row_values.append(cell_text)
            if row_values:
                chunks.append(" | ".join(row_values))

    return _clean_text("\n".join(chunks))


def extract_resume_text(file_path: str) -> str:
    """Dispatch text extraction based on file extension and validate signature."""
    ext = Path(file_path).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file format. Please upload a PDF or DOCX file.")

    if not validate_magic_bytes(file_path, ext):
        raise ValueError(
            f"The uploaded file does not appear to be a valid {ext.upper()} document."
        )

    if ext == "pdf":
        text = extract_text_from_pdf(file_path)
    else:
        text = extract_text_from_docx(file_path)

    if len(text.strip()) < 25:
        raise ValueError(
            "Could not extract enough readable text from this file. "
            "If it is a scanned image PDF, please upload a text-based PDF or DOCX."
        )
    return text
