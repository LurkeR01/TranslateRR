from aiogram.types import InlineKeyboardButton

languages = [
    [
        InlineKeyboardButton(text="Chinese (simplified)", callback_data="lang:ZH-HANS"),
        InlineKeyboardButton(text="English", callback_data="lang:en-us"),
    ],
    [
        InlineKeyboardButton(text="French", callback_data="lang:fr"),
        InlineKeyboardButton(text="German", callback_data="lang:de"),
    ],
    [
        InlineKeyboardButton(text="Italian", callback_data="lang:it"),
        InlineKeyboardButton(text="Japanese", callback_data="lang:ja"),
    ],
    [
        InlineKeyboardButton(text="Latvian", callback_data="lang:lv"),
        InlineKeyboardButton(text="Polish", callback_data="lang:pl"),
    ],
    [
        InlineKeyboardButton(text="Russian", callback_data="lang:ru"),
        InlineKeyboardButton(text="Spanish", callback_data="lang:es"),
    ],
    [
        InlineKeyboardButton(text="Turkish", callback_data="lang:tr"),
        InlineKeyboardButton(text="Ukrainian", callback_data="lang:uk"),
    ]
]

