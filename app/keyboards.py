from aiogram.utils.keyboard import ReplyKeyboardBuilder
def main_menu():
    kb=ReplyKeyboardBuilder()
    for t in ["معلومات حسابي","شحن محفظتي","شحن منتجات اوتو","شحن منتجات يدوي","تواصل مع الدعم"]:
        kb.button(text=t)
    kb.adjust(2,2,1)
    return kb.as_markup(resize_keyboard=True)
