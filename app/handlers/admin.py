from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from ..config import settings
from ..db import SessionLocal
from ..models import TopUpRequest, User, Order, Setting, Product, PaymentMethod

router = Router()
def is_admin(uid:int)->bool: return uid in settings.admin_ids

@router.message(Command("admin"))
async def admin_help(m: Message):
    if not is_admin(m.from_user.id): return await m.answer("غير مصرح.")
    await m.answer("لوحة الإدمن 🛠\\n/orders | /users\\n/addproduct <cat>|<name>|<price>|<code>\\n/delproduct <code>\\n/listproducts [cat]\\n/addpay <name>|<details>\\n/delpay <id>\\n/listpay\\n/addbal <user_id> <amount>\\n/subbal <user_id> <amount>\\n/ban <user_id> | /unban <user_id>\\n/setstatus <order_id> <completed|failed|processing>\\n/broadcast <message>")

@router.message(Command("orders"))
async def orders(m: Message):
    if not is_admin(m.from_user.id): return
    async with SessionLocal() as s:
        r=await s.execute("SELECT id,category,product_name,price,status FROM orders ORDER BY id DESC LIMIT 15"); rows=r.all()
    if not rows: return await m.answer("لا توجد طلبات.")
    await m.answer("\\n".join(["أحدث الطلبات:"]+[f"#{i} | {c} | {n} | {p} | {st}" for i,c,n,p,st in rows]))

@router.message(Command("users"))
async def users(m: Message):
    if not is_admin(m.from_user.id): return
    async with SessionLocal() as s:
        r=await s.execute("SELECT tg_id,username,balance,is_banned FROM users ORDER BY id DESC LIMIT 15"); rows=r.all()
    if not rows: return await m.answer("لا مستخدمين.")
    await m.answer("\\n".join(["أحدث المستخدمين:"]+[f"{tg} | @{u or '-'} | {b} | {'🚫' if ban else '✅'}" for tg,u,b,ban in rows]))

@router.message(Command("addproduct"))
async def addproduct(m: Message):
    if not is_admin(m.from_user.id): return
    try: _,rest=m.text.split(" ",1); c,n,ps,code=[p.strip() for p in rest.split("|")]; p=int(ps)
    except: return await m.answer("صيغة: /addproduct الفئة|الاسم|السعر|الكود")
    async with SessionLocal() as s:
        await s.execute("INSERT INTO products(category,name,price,code) VALUES(:c,:n,:p,:code)", {"c":c,"n":n,"p":p,"code":code}); await s.commit()
    await m.answer("تمت إضافة المنتج ✅")

@router.message(Command("delproduct"))
async def delproduct(m: Message):
    if not is_admin(m.from_user.id): return
    try: code=m.text.split(" ",1)[1].strip()
    except: return await m.answer("صيغة: /delproduct الكود")
    async with SessionLocal() as s:
        await s.execute("DELETE FROM products WHERE code=:c", {"c":code}); await s.commit()
    await m.answer("تم الحذف (إن وجد).")

@router.message(Command("listproducts"))
async def listproducts(m: Message):
    if not is_admin(m.from_user.id): return
    parts=m.text.split(" ",1); cat=parts[1].strip() if len(parts)>1 else None
    q="SELECT category,name,price,code FROM products"+(" WHERE category=:c" if cat else "")+" ORDER BY id DESC LIMIT 50"
    params={"c":cat} if cat else {}
    async with SessionLocal() as s:
        r=await s.execute(q, params); rows=r.all()
    if not rows: return await m.answer("لا توجد منتجات.")
    await m.answer("\\n".join(["المنتجات:"]+[f"{c} | {n} | {p} | {code}" for c,n,p,code in rows]))

@router.message(Command("addpay"))
async def addpay(m: Message):
    if not is_admin(m.from_user.id): return
    try: _,rest=m.text.split(" ",1); name,details=[p.strip() for p in rest.split("|",1)]
    except: return await m.answer("صيغة: /addpay الاسم|التفاصيل")
    async with SessionLocal() as s:
        await s.execute("INSERT INTO payment_methods(name,details,active) VALUES(:n,:d,1)", {"n":name,"d":details}); await s.commit()
    await m.answer("أُضيفت وسيلة الدفع ✅")

@router.message(Command("delpay"))
async def delpay(m: Message):
    if not is_admin(m.from_user.id): return
    try: pid=int(m.text.split(" ",1)[1])
    except: return await m.answer("صيغة: /delpay <id>")
    async with SessionLocal() as s:
        await s.execute("DELETE FROM payment_methods WHERE id=:i", {"i":pid}); await s.commit()
    await m.answer("تم الحذف (إن وجد).")

@router.message(Command("listpay"))
async def listpay(m: Message):
    if not is_admin(m.from_user.id): return
    async with SessionLocal() as s:
        r=await s.execute("SELECT id,name,details,active FROM payment_methods ORDER BY id DESC"); rows=r.all()
    if not rows: return await m.answer("لا توجد وسائل دفع.")
    await m.answer("\\n".join(["وسائل الدفع:"]+[f"#{i} | {n} | {d} | {'✅' if a else '❌'}" for i,n,d,a in rows]))

@router.message(Command("addbal"))
async def addbal(m: Message):
    if not is_admin(m.from_user.id): return
    try: _,uid,a=m.text.split(maxsplit=2); uid=int(uid); a=int(a)
    except: return await m.answer("صيغة: /addbal <user_id> <amount>")
    async with SessionLocal() as s:
        await s.execute("INSERT INTO users(tg_id,username,balance,is_banned) VALUES(:tg,'',0,0) ON CONFLICT(tg_id) DO NOTHING", {"tg":uid})
        await s.execute("UPDATE users SET balance = balance + :a WHERE tg_id=:tg", {"a":a,"tg":uid}); await s.commit()
    await m.answer("تمت إضافة الرصيد ✅")

@router.message(Command("subbal"))
async def subbal(m: Message):
    if not is_admin(m.from_user.id): return
    try: _,uid,a=m.text.split(maxsplit=2); uid=int(uid); a=int(a)
    except: return await m.answer("صيغة: /subbal <user_id> <amount>")
    async with SessionLocal() as s:
        await s.execute("UPDATE users SET balance = MAX(balance - :a, 0) WHERE tg_id=:tg", {"a":a,"tg":uid}); await s.commit()
    await m.answer("تم خصم الرصيد ✅")

@router.message(Command("ban"))
async def ban(m: Message):
    if not is_admin(m.from_user.id): return
    try: uid=int(m.text.split(" ",1)[1])
    except: return await m.answer("صيغة: /ban <user_id>")
    async with SessionLocal() as s:
        await s.execute("UPDATE users SET is_banned=1 WHERE tg_id=:tg", {"tg":uid}); await s.commit()
    await m.answer("تم حظر المستخدم 🚫")

@router.message(Command("unban"))
async def unban(m: Message):
    if not is_admin(m.from_user.id): return
    try: uid=int(m.text.split(" ",1)[1])
    except: return await m.answer("صيغة: /unban <user_id>")
    async with SessionLocal() as s:
        await s.execute("UPDATE users SET is_banned=0 WHERE tg_id=:tg", {"tg":uid}); await s.commit()
    await m.answer("تم فك الحظر ✅")

@router.message(Command("setstatus"))
async def setstatus(m: Message):
    if not is_admin(m.from_user.id): return
    try: _,oid,st=m.text.split(maxsplit=2); oid=int(oid); assert st in ("completed","failed","processing")
    except: return await m.answer("صيغة: /setstatus <order_id> <completed|failed|processing>")
    async with SessionLocal() as s:
        await s.execute("UPDATE orders SET status=:s WHERE id=:oid", {"s":st,"oid":oid}); await s.commit()
    await m.answer("تم تحديث حالة الطلب ✅")

@router.message(Command("broadcast"))
async def broadcast(m: Message):
    if not is_admin(m.from_user.id): return
    try: text=m.text.split(" ",1)[1]
    except: return await m.answer("أرسل النص بعد الأمر مباشرة: /broadcast نص الرسالة")
    async with SessionLocal() as s:
        r=await s.execute("SELECT tg_id FROM users"); users=[u[0] for u in r.all()]
    sent=0
    for uid in users:
        try: await m.bot.send_message(uid, text); sent+=1
        except: pass
    await m.answer(f"تم الإرسال إلى {sent} مستخدم.")
