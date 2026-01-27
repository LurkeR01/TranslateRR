import os
from pathlib import Path

from Services.extract_audio import extract_audio


class SpeechToTextService(object):
    def __init__(self, model):
        self.model = model

    def ConvertSpeechToText(self, media_path: str) -> str:
        if not os.path.exists(media_path):
            raise ValueError("Файл не знайдено")

        ext = Path(media_path).suffix.lower()

        # Если это видео — сначала вытаскиваем аудио
        if ext in {".mp4", ".mov", ".avi", ".mkv"}:
            audio_path = media_path.rsplit(".", 1)[0] + ".wav"
            extract_audio(media_path, audio_path)
            media_path = audio_path

        result = self.model.transcribe(
            media_path,
            language=None,
            fp16=False
        )

        text = (result.get("text") or "").strip()
        segments = result.get("segments") or []

        # 1. Пусто или почти пусто
        if not text or len(text) < 5:
            raise ValueError("Мова не розпізнана")

        # 2. Типичные галлюцинации Whisper
        garbage_phrases = {
            "thank you",
            "thanks",
            "thanks for watching",
            "bye",
            "okay",
            "ok"
        }

        if text.lower().strip() in garbage_phrases:
            raise ValueError("Мова не розпізнана")

        # 3. Анализ confidence
        if segments:
            avg_logprob = sum(s["avg_logprob"] for s in segments) / len(segments)
            no_speech_prob = max(s.get("no_speech_prob", 0) for s in segments)

            if avg_logprob < -1.0 or no_speech_prob > 0.6:
                raise ValueError("Мова не розпізнана")

        return text
