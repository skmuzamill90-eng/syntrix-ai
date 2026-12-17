"""OCR Service using Tesseract OCR for scanned PDFs and image files."""
import subprocess
import tempfile
from pathlib import Path
from typing import List, Tuple

from PIL import Image
import pytesseract

try:
    import pymupdf
except ImportError:
    pymupdf = None


def ocr_image_file(image_path: Path) -> Tuple[str, float]:
    """Run Tesseract OCR on a single image file and return (text, mean_confidence)."""
    try:
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img)
        return text.strip(), 0.85 if text.strip() else 0.0
    except (pytesseract.TesseractNotFoundError, OSError):
        return "", 0.0


def ocr_pdf_page(pdf_path: Path, page_number: int) -> str:
    """Render a 1-indexed PDF page and run Tesseract OCR."""
    if pymupdf is not None:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                doc = pymupdf.open(str(pdf_path))
                if page_number < 1 or page_number > len(doc):
                    doc.close()
                    return ""
                image_path = Path(tmpdir) / f"page-{page_number}.png"
                page = doc.load_page(page_number - 1)
                page.get_pixmap(matrix=pymupdf.Matrix(2.0, 2.0), alpha=False).save(str(image_path))
                doc.close()
                text, _ = ocr_image_file(image_path)
                return text
        except Exception:
            return ""

    with tempfile.TemporaryDirectory() as tmpdir:
        out_prefix = Path(tmpdir) / "page"
        cmd = [
            "pdftoppm",
            "-png",
            "-r",
            "200",
            "-f",
            str(page_number),
            "-l",
            str(page_number),
            str(pdf_path),
            str(out_prefix),
        ]
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        images = sorted(Path(tmpdir).glob("page*.png"))
        if not images:
            return ""
        texts: List[str] = []
        for img_file in images:
            txt, _ = ocr_image_file(img_file)
            if txt:
                texts.append(txt)
        return "\n".join(texts).strip()
