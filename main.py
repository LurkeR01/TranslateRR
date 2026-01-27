import asyncio
import os
import time
import deepl
import whisper

from aiogram import Bot, Dispatcher, types, F, Router
from aiogram.client.default import DefaultBotProperties
from aiohttp import ClientTimeout
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    BotCommand,
    Message
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import *
from laguages import languages

from Services.SpeechToTextService import SpeechToTextService
from Services.TranslationService import TranslationService
from Services.extract_audio import extract_audio
from Services.ImageToTextService import ImageToTextService
from Services.TextFileReaderService import TextFileReaderService


# ================== INIT ==================

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode="HTML"),
    timeout = ClientTimeout(total=300))
dp = Dispatcher()

router = Router()
dp.include_router(router)

model = whisper.load_model("medium")
speech_service = SpeechToTextService(model)

deepl_client = deepl.DeepLClient(DEEPL_TOKEN)
translation_service = TranslationService(deepl_client)


# ================== STATES ==================

class FileStates(StatesGroup):
    waiting_file = State()
    waiting_ocr_lang = State()


class ImageStates(StatesGroup):
    waiting_image = State()
    waiting_ocr_lang = State()


class VoiceStates(StatesGroup):
    waiting_voice = State()


# ================== BUTTON TEXTS ==================

BTN_VOICE = "Надіслати голосове/кружок 🗣️"
BTN_IMAGE = "Надіслати зображення 🖼️"
BTN_FILE  = "Надіслати текстовий файл 📄"
BTN_MEDIA = "Надіслати аудіо/відео файл 🎵🎬"


# ================== KEYBOARDS ==================

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=BTN_VOICE), KeyboardButton(text=BTN_IMAGE)],
        [KeyboardButton(text=BTN_FILE), KeyboardButton(text=BTN_MEDIA)]
    ],
    resize_keyboard=True
)

ocr_lang_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="Українська 🇺🇦", callback_data="ocr:ukr"),
            InlineKeyboardButton(text="English 🇬🇧", callback_data="ocr:eng")
        ],
        [
            InlineKeyboardButton(text="Polski 🇵🇱", callback_data="ocr:pol"),
            InlineKeyboardButton(text="Deutsch 🇩🇪", callback_data="ocr:deu")
        ],
        [
            InlineKeyboardButton(text="Français 🇫🇷", callback_data="ocr:fra"),
            InlineKeyboardButton(text="Italiano 🇮🇹", callback_data="ocr:ita")
        ],
        [
            InlineKeyboardButton(text="Español 🇪🇸", callback_data="ocr:spa"),
            InlineKeyboardButton(text="Русский", callback_data="ocr:rus")
        ],
        [
            InlineKeyboardButton(text="Türkçe 🇹🇷", callback_data="ocr:tur"),
            InlineKeyboardButton(text="日本語 🇯🇵", callback_data="ocr:jpn")
        ],
        [
            InlineKeyboardButton(text="Latviešu 🇱🇻", callback_data="ocr:lav")
        ]
    ]
)



# ================== HELPERS ==================

MAX_LEN = 4000


async def send_long_text(message: types.Message, text: str, reply_markup=None):
    for i in range(0, len(text), MAX_LEN):
        await message.answer(
            text[i:i + MAX_LEN],
            reply_markup=reply_markup if i + MAX_LEN >= len(text) else None
        )


async def send_text_with_translate(message: types.Message, text: str):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Перекласти 🌐", callback_data="translate")]
        ]
    )
    await send_long_text(message, text, kb)


async def show_chat_action(chat_id: int, action: str, stop_event: asyncio.Event):
    try:
        while not stop_event.is_set():
            await bot.send_chat_action(chat_id, action)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass


# ================== CLEANUP ==================

def cleanup_uploads(folder="uploads", max_age_seconds=600):
    if not os.path.exists(folder):
        return

    now = time.time()
    for f in os.listdir(folder):
        path = os.path.join(folder, f)
        if os.path.isfile(path) and now - os.path.getmtime(path) > max_age_seconds:
            try:
                os.remove(path)
            except Exception:
                pass


async def cleanup_task():
    while True:
        cleanup_uploads()
        await asyncio.sleep(300)


# ================== START ==================

@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Привіт! Обери дію:", reply_markup=main_menu)


# ================== GLOBAL MENU SWITCH ==================

@dp.message(F.text.in_({BTN_VOICE, BTN_IMAGE, BTN_FILE, BTN_MEDIA}))
async def switch_mode(message: types.Message, state: FSMContext):
    await state.clear()

    if message.text == BTN_FILE:
        await state.set_state(FileStates.waiting_file)
        await message.answer("Надішли текстовий файл 📄")

    elif message.text == BTN_IMAGE:
        await state.set_state(ImageStates.waiting_image)
        await message.answer("Надішли зображення 🖼️")

    else:
        await state.set_state(VoiceStates.waiting_voice)
        await message.answer("Надішли голосове, аудіо або відео 🗣️")


# ================== FILES ==================

@dp.message(FileStates.waiting_file, F.document)
async def handle_file(message: types.Message, state: FSMContext):
    doc = message.document
    ext = doc.file_name.split(".")[-1].lower()

    os.makedirs("uploads", exist_ok=True)
    path = f"uploads/{doc.file_unique_id}.{ext}"

    await bot.download(doc, path)

    try:
        text = TextFileReaderService.extract_text_from_file(path)
        await state.update_data(full_text=text)
        await send_text_with_translate(message, text)
    except ValueError as e:
        if "OCR" in str(e):
            await state.update_data(file_path=path)
            await state.set_state(FileStates.waiting_ocr_lang)
            await message.answer("Обери мову OCR:", reply_markup=ocr_lang_keyboard)
        else:
            await message.answer(str(e))


@dp.callback_query(FileStates.waiting_ocr_lang, F.data.startswith("ocr:"))
async def file_ocr(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = callback.data.split(":")[1]
    data = await state.get_data()

    text = TextFileReaderService.extract_text_from_file(data["file_path"], lang)
    await state.update_data(full_text=text)
    await callback.message.edit_reply_markup(None)
    await send_text_with_translate(callback.message, text)


@dp.message(FileStates.waiting_ocr_lang)
async def waiting_ocr_lang_only_buttons(message: types.Message):
    await message.answer(
        "⬆️ Обери мову OCR кнопками вище.\n"
        "Повідомлення тут не обробляються."
    )



@dp.message(FileStates.waiting_file)
async def wrong_file_type(message: types.Message):
    await message.answer(
        "❌ Зараз очікую <b>текстовий файл</b> (PDF, DOCX, TXT).\n"
        "Будь ласка, надішли документ 📄",
        parse_mode="HTML"
    )


# ================== IMAGE ==================

@dp.message(ImageStates.waiting_image, F.photo)
async def image_handler(message: types.Message, state: FSMContext):
    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)

    os.makedirs("uploads", exist_ok=True)
    path = f"uploads/{photo.file_unique_id}.jpg"
    await bot.download_file(file.file_path, path)

    await state.update_data(image_path=path)
    await state.set_state(ImageStates.waiting_ocr_lang)
    await message.answer("Обери мову:", reply_markup=ocr_lang_keyboard)


@dp.callback_query(ImageStates.waiting_ocr_lang, F.data.startswith("ocr:"))
async def image_ocr(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = callback.data.split(":")[1]
    data = await state.get_data()

    text = ImageToTextService.image_to_text(data["image_path"], lang)
    await state.update_data(full_text=text)
    await callback.message.edit_reply_markup(None)
    await send_text_with_translate(callback.message, text)


@dp.message(ImageStates.waiting_ocr_lang)
async def image_waiting_ocr_only_buttons(message: types.Message):
    await message.answer(
        "⬆️ Спочатку обери мову розпізнавання OCR кнопками."
    )



@dp.message(ImageStates.waiting_image)
async def wrong_image_type(message: types.Message):
    await message.answer(
        "❌ Тут очікується <b>зображення</b>.\n"
        "Надішли фото 🖼️",
        parse_mode="HTML"
    )


# ================== VOICE / MEDIA ==================

@dp.message(VoiceStates.waiting_voice, F.voice | F.video_note | F.audio | F.video)
async def voice_handler(message: types.Message, state: FSMContext):
    os.makedirs("uploads", exist_ok=True)

    stop_event = asyncio.Event()
    typing_task = asyncio.create_task(
        show_chat_action(message.chat.id, "typing", stop_event)
    )

    try:
        if message.voice:
            file = await bot.get_file(message.voice.file_id)
            path = f"uploads/{message.voice.file_unique_id}.ogg"
            try:
                await bot.download_file(file.file_path, path)
            except asyncio.TimeoutError:
                await message.answer(
                    "Файл завантажується занадто довго. "
                    "Спробуйте ще раз або надішліть файл меншого розміру."
                )
                return

        elif message.video_note:
            file = await bot.get_file(message.video_note.file_id)
            path = f"uploads/{message.video_note.file_unique_id}.mp4"
            try:
                await bot.download_file(file.file_path, path)
            except asyncio.TimeoutError:
                await message.answer(
                    "Файл завантажується занадто довго. "
                    "Спробуйте ще раз або надішліть файл меншого розміру."
                )
                return

        elif message.audio:
            file = await bot.get_file(message.audio.file_id)
            path = f"uploads/{message.audio.file_unique_id}.mp3"
            try:
                await bot.download_file(file.file_path, path)
            except asyncio.TimeoutError:
                await message.answer(
                    "Файл завантажується занадто довго. "
                    "Спробуйте ще раз або надішліть файл меншого розміру."
                )
                return

        elif message.video:
            file = await bot.get_file(message.video.file_id)
            path = f"uploads/{message.video.file_unique_id}.mp4"
            try:
                await bot.download_file(file.file_path, path)
            except asyncio.TimeoutError:
                await message.answer(
                    "Файл завантажується занадто довго. "
                    "Спробуйте ще раз або надішліть файл меншого розміру."
                )
                return

        else:
            await message.answer("Непідтримуваний формат")
            return

        text = speech_service.ConvertSpeechToText(path)

        if not text or len(text.strip()) < 3:
            raise ValueError("❌ Мову не вдалося розпізнати.")

    except ValueError as e:
        await message.answer(str(e))
        return

    finally:
        stop_event.set()
        typing_task.cancel()

    await state.update_data(full_text=text)
    await send_text_with_translate(message, text)


@dp.message(VoiceStates.waiting_voice)
async def wrong_voice_type(message: types.Message):
    await message.answer(
        "❌ Очікую <b>голосове, аудіо або відео</b>.\n"
        "Текст тут не підійде 🗣️",
        parse_mode="HTML"
    )


# ================== TRANSLATE ==================

@dp.callback_query(F.data == "translate")
async def translate_menu(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup(inline_keyboard=languages)
    )


@dp.callback_query(F.data.startswith("lang:"))
async def translate(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = callback.data.split(":")[1]
    text = (await state.get_data()).get("full_text")
    if text:
        await send_long_text(callback.message, translation_service.translate(text, lang))


# ================== RUN ==================
@router.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "📌 <b>Інструкція користування ботом</b>\n\n"
        "Цей бот призначений для перетворення різних типів файлів у текст "
        "та перекладу тексту на обрану мову.\n\n"

        "🔹 <b>Що вміє бот:</b>\n"
        "• Розпізнає голосові повідомлення та відео-кружки\n"
        "• Зчитує текст з зображень (OCR)\n"
        "• Обробляє PDF, DOCX та інші текстові файли\n"
        "• Перекладає отриманий текст на обрану мову\n\n"

        "🔹 <b>Як користуватись:</b>\n"
        "1. Надішліть боту файл або повідомлення (аудіо, відео, фото, документ)\n"
        "2. За потреби оберіть мову розпізнавання або перекладу\n"
        "3. Отримайте текстовий результат у чаті\n\n"

        "🔹 <b>Додатково:</b>\n"
        "• Бот підтримує роботу з кількома мовами\n"
        "• Обробка файлів відбувається автоматично\n\n"

        "Якщо щось не працює або формат файлу не підтримується — бот повідомить про помилку."
        ,
        parse_mode="HTML"
    )


async def main():
    await bot.set_my_commands([
        BotCommand(command="start", description="Запуск"),
        BotCommand(command="help", description="Допомога"),
    ])
    asyncio.create_task(cleanup_task())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
