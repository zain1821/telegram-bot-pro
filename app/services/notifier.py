from aiogram import Bot
async def notify_admins(bot: Bot, admin_ids: list[int], text: str, reply_markup=None):
    for admin in admin_ids:
        try: await bot.send_message(admin, text, reply_markup=reply_markup)
        except: pass
