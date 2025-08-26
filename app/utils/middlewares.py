from aiogram import BaseMiddleware
from aiogram.types import Message
from typing import Callable, Dict, Any, Awaitable
import time
from ..db import SessionLocal
class ThrottleMiddleware(BaseMiddleware):
    def __init__(self, rate_limit: float = 0.3):
        self.rate_limit = rate_limit; self.last_time: dict[int,float] = {}
    async def __call__(self, handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]], event: Message, data: Dict[str, Any]) -> Any:
        uid = event.from_user.id if event.from_user else 0
        now=time.time(); last=self.last_time.get(uid,0)
        if now-last<self.rate_limit: return
        self.last_time[uid]=now; return await handler(event,data)
class BannedMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try: uid=event.from_user.id; txt=getattr(event,"text","") or ""
        except: return await handler(event, data)
        if any(txt.startswith(cmd) for cmd in ("/start","/admin","/addbal","/subbal","/ban","/unban","/broadcast","/addproduct","/delproduct","/listproducts","/addpay","/delpay","/listpay","/setstatus","/orders","/users")):
            return await handler(event, data)
        async with SessionLocal() as s:
            res=await s.execute("SELECT is_banned FROM users WHERE tg_id=:tg", {"tg": uid})
            row=res.first()
            if row and row[0]:
                try: await event.answer("تم حظرك من استخدام البوت. للتواصل: @zainoas")
                except: pass
                return
        return await handler(event, data)
