import pytesseract
from PIL import Image
import cv2

class ImageToTextService(object):
    @staticmethod
    def image_to_text(image_path: str, lang: str) -> str:
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)

        img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

        _, img = cv2.threshold(
            img, 0, 255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )

        config = "--oem 1 --psm 6"

        text = pytesseract.image_to_string(
            img,
            lang=lang,
            config=config
        )

        return text.strip()