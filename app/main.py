import asyncio
from aiogram import Bot, Dispatcher
from .config import settings
from .utils.logger import setup_logging
from .utils.middlewares import ThrottleMiddleware, BannedMiddleware
from .db import init_db, SessionLocal
log=setup_logging()
async def seed_data():
    async with SessionLocal() as s:
        await s.execute("INSERT INTO settings(key,value) VALUES('maintenance','off') ON CONFLICT(key) DO NOTHING")
        ex=await s.execute("SELECT COUNT(*) FROM products WHERE category='العاب'"); 
        if ex.first()[0]==0:
            for c,n,p,code in [('العاب','PUBG - 60 UC',8800,'PUBG-60'),('العاب','PUBG - 325 UC',44100,'PUBG-325'),('العاب','PUBG - 660 UC',87200,'PUBG-660'),('العاب','PUBG - 1800 UC',221000,'PUBG-1800'),('العاب','Free Fire - 100 Diamonds',9000,'FF-100'),('العاب','Free Fire - 310 Diamonds',26000,'FF-310'),('العاب','Free Fire - 520 Diamonds',42000,'FF-520'),('العاب','Free Fire - 1060 Diamonds',82000,'FF-1060')]:
                await s.execute("INSERT INTO products(category,name,price,code) VALUES(:c,:n,:p,:code)", {"c":c,"n":n,"p":p,"code":code})
        ex2=await s.execute("SELECT COUNT(*) FROM payment_methods")
        if ex2.first()[0]==0:
            await s.execute("INSERT INTO payment_methods(name,details,active) VALUES(:n,:d,1)", {"n":"سيريتل كاش","d":f"حوّل إلى الرقم: {settings.syriatel_number}"})
        await s.commit()
async def main():
    if not settings.bot_token: raise RuntimeError("BOT_TOKEN غير مضبوط.")
    await init_db(); await seed_data()
    bot=Bot(settings.bot_token, parse_mode="HTML")
    dp=Dispatcher()
    dp.message.middleware(BannedMiddleware()); dp.message.middleware(ThrottleMiddleware())
    from .handlers import user as user_handlers, admin as admin_handlers
    dp.include_router(user_handlers.router); dp.include_router(admin_handlers.router)
    log.info("Bot is up. Admins: %s", settings.admin_ids)
    await dp.start_polling(bot)
if __name__=="__main__":
    try: asyncio.run(main())
    except (KeyboardInterrupt, SystemExit): pass
