from pathlib import Path
from docx import Document
from PyPDF2 import PdfReader
from pdf2image import convert_from_path

from Services.ImageToTextService import ImageToTextService


class TextFileReaderService:

    # === ПУБЛИЧНЫЙ МЕТОД ===
    @classmethod
    def extract_text_from_file(cls, path: str, ocr_lang: str | None = None) -> str:
        ext = Path(path).suffix.lower()

        if ext in {".txt", ".md", ".csv", ".json", ".xml", ".log"}:
            return cls._read_text_file(path)

        if ext == ".docx":
            return cls._read_docx(path)

        if ext == ".pdf":
            return cls._read_pdf(path, ocr_lang)

        raise ValueError("Непідтримуваний тип файлу")

    # === ПРИВАТНІ МЕТОДИ ===

    @staticmethod
    def _read_text_file(path: str) -> str:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    @staticmethod
    def _read_docx(path: str) -> str:
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)

    @classmethod
    def _read_pdf(cls, path: str, ocr_lang: str | None) -> str:
        reader = PdfReader(path)
        result = []

        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""

            if cls._is_text_meaningful(text):
                result.append(text)
            else:
                if not ocr_lang:
                    raise ValueError("PDF містить скани, потрібен OCR")

                image_path = cls._pdf_page_to_image(path, i)
                ocr_text = ImageToTextService.image_to_text(image_path, ocr_lang)
                result.append(ocr_text)

        return "\n".join(result)

    @staticmethod
    def _is_text_meaningful(text: str) -> bool:
        return bool(text and len(text.strip()) > 20)

    @staticmethod
    def _pdf_page_to_image(pdf_path: str, page_index: int) -> str:
        images = convert_from_path(
            pdf_path,
            dpi=300,
            first_page=page_index + 1,
            last_page=page_index + 1
        )

        Path("temp").mkdir(exist_ok=True)
        image_path = f"temp/page_{page_index}.png"
        images[0].save(image_path, "PNG")

        return image_path
