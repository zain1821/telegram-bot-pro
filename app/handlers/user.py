from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from ..db import SessionLocal
from ..models import User, TopUpRequest, Order, Product, PaymentMethod
from ..keyboards import main_menu
from ..services.payment import parse_payment
from ..services.notifier import notify_admins
from ..config import settings
from ..services.provider import ExternalProvider, ProviderError

router = Router()

class TopUpFSM(StatesGroup):
    waiting_details = State()
class AutoOrderFSM(StatesGroup):
    choosing_category = State()
    choosing_product = State()
    waiting_identifier = State()
class ManualOrderFSM(StatesGroup):
    waiting_details = State()

@router.message(F.text == "/start")
async def start_cmd(m: Message):
    async with SessionLocal() as s:
        r=await s.execute("SELECT id FROM users WHERE tg_id=:tg", {"tg": m.from_user.id})
        if not r.first():
            s.add(User(tg_id=m.from_user.id, username=m.from_user.username or "")); await s.commit()
    await m.answer("أهلاً بك 👋\\nاختر من القائمة:", reply_markup=main_menu())

@router.message(F.text == "تواصل مع الدعم")
async def support(m: Message):
    ch=(settings.pay_channel or "").strip()
    await m.answer("للدعم والاستفسار راسل الإدمن: @zainoas"+(f"\\nقناتنا: {ch}" if ch else ""))

@router.message(F.text == "معلومات حسابي")
async def my_info(m: Message):
    async with SessionLocal() as s:
        r=await s.execute("SELECT balance,is_banned FROM users WHERE tg_id=:tg", {"tg": m.from_user.id}); row=r.first()
        bal=row[0] if row else 0; banned=bool(row[1]) if row else False
        r2=await s.execute("SELECT COUNT(*) FROM orders WHERE user_id=(SELECT id FROM users WHERE tg_id=:tg)", {"tg": m.from_user.id})
        cnt=r2.first()[0]
    await m.answer(f"رصيدك: <b>{bal}</b> ل.س\\nالحالة: {'🚫 محظور' if banned else '✅ نشط'}\\nعدد الطلبات: {cnt}\\nID: <code>{m.from_user.id}</code>")

@router.message(F.text == "شحن محفظتي")
async def topup_start(m: Message, state: FSMContext):
    async with SessionLocal() as s:
        rs=await s.execute("SELECT name,details FROM payment_methods WHERE active=1"); methods=rs.all()
    lines=["طرق الدفع المتاحة:"]+[f"{i}) {n}: {d}" for i,(n,d) in enumerate(methods,1)] or [f"- سيريتل كاش: {settings.syriatel_number}"]
    lines.append("\\nأرسل <رقم التحويل> ثم <المبلغ> في رسالة واحدة. مثال: 123456 12500")
    await state.set_state(TopUpFSM.waiting_details); await m.answer("\\n".join(lines))

@router.message(TopUpFSM.waiting_details)
async def topup_details(m: Message, state: FSMContext):
    parsed=parse_payment(m.text or "")
    if not parsed: return await m.answer("لم أفهم البيانات. أرسل بالشكل: 123456 12500")
    ref,amount=parsed
    async with SessionLocal() as s:
        r=await s.execute("SELECT id FROM users WHERE tg_id=:tg", {"tg": m.from_user.id}); row=r.first()
        if row: uid=row[0]
        else:
            u=User(tg_id=m.from_user.id, username=m.from_user.username or ""); s.add(u); await s.flush(); uid=u.id
        top=TopUpRequest(user_id=uid, amount=amount, ref=ref); s.add(top); await s.commit()
    await notify_admins(m.bot, settings.admin_ids, f"طلب شحن جديد 💳\\nالمستخدم: @{m.from_user.username or m.from_user.id}\\nالمبلغ: {amount}\\nرقم التحويل: {ref}")
    await m.answer("تم إرسال طلبك للإدمن للمراجعة ✅"); await state.clear()

@router.message(F.text == "شحن منتجات اوتو")
async def auto_start(m: Message, state: FSMContext):
    await m.answer("اختر الفئة:\\n1) العاب\\n2) تطبيقات\\n\\nأرسل 1 أو 2."); await state.set_state(AutoOrderFSM.choosing_category)

@router.message(AutoOrderFSM.choosing_category, F.text.regexp(r"^[12]$"))
async def auto_pick_cat(m: Message, state: FSMContext):
    cat="العاب" if m.text=="1" else "تطبيقات"; await state.update_data(category=cat)
    async with SessionLocal() as s:
        rs=await s.execute("SELECT name,price,code FROM products WHERE category=:c ORDER BY id DESC LIMIT 20", {"c": cat}); prods=rs.all()
    if not prods: return await m.answer("لا توجد منتجات في هذه الفئة حالياً.")
    mp={}; lines=[f"منتجات {cat}:"]; 
    for i,(n,p,c) in enumerate(prods,1): mp[str(i)]={"code":c,"name":n,"price":int(p)}; lines.append(f"{i}) {n} — {p} ل.س")
    await state.update_data(prod_map=mp); await m.answer("\\n".join(lines)+"\\n\\nأرسل رقم الخيار."); await state.set_state(AutoOrderFSM.choosing_product)

@router.message(AutoOrderFSM.choosing_product, F.text.regexp(r"^\\d+$"))
async def auto_pick_product(m: Message, state: FSMContext):
    d=await state.get_data(); mp=d.get("prod_map",{}); ch=mp.get(m.text)
    if not ch: return await m.answer("خيار غير صالح.")
    await state.update_data(product=ch); await m.answer("أرسل المعرف/ID المرتبط بالطلب (Player ID / الإيميل...)."); await state.set_state(AutoOrderFSM.waiting_identifier)

@router.message(AutoOrderFSM.waiting_identifier)
async def auto_make_order(m: Message, state: FSMContext):
    ident=(m.text or "").strip(); d=await state.get_data(); cat=d.get("category","العاب"); prod=d.get("product")
    if not prod: return await m.answer("انتهت الجلسة، ابدأ من جديد /start")
    price=int(prod['price'])
    async with SessionLocal() as s:
        r=await s.execute("SELECT id,balance FROM users WHERE tg_id=:tg", {"tg": m.from_user.id}); row=r.first()
        if row: uid,bal=row
        else:
            u=User(tg_id=m.from_user.id, username=m.from_user.username or ""); s.add(u); await s.flush(); uid,bal=u.id,0
        if bal<price: await s.commit(); return await m.answer(f"رصيد غير كافٍ. السعر: {price} — رصيدك: {bal}")
        o=Order(user_id=uid, category=cat, product_code=prod['code'], product_name=prod['name'], price=price, identifier=ident, status="new")
        s.add(o); await s.execute("UPDATE users SET balance=balance-:p WHERE id=:uid", {"p":price,"uid":uid}); await s.commit(); oid=o.id
    from ..services.provider import ExternalProvider, ProviderError
    prov=ExternalProvider()
    try: ext=await prov.create_order(category=cat, product_code=prod['code'], identifier=ident); st,nt="processing",""
    except ProviderError as e: ext,st,nt=None,"failed",str(e)
    async with SessionLocal() as s:
        await s.execute("UPDATE orders SET external_id=:e,status=:s,note=:n WHERE id=:oid", {"e":ext,"s":st,"n":nt,"oid":oid}); await s.commit()
    if st=="failed":
        async with SessionLocal() as s:
            await s.execute("UPDATE users SET balance=balance+:p WHERE tg_id=:tg", {"p":price,"tg":m.from_user.id}); await s.commit()
        return await m.answer("فشل تنفيذ الطلب عند المزود. تم إرجاع الرصيد.")
    await m.answer(f"تم إنشاء طلبك ✅\\nرقم الطلب: {oid}\\nمرجع خارجي: {ext or '-'}"); await state.clear()

@router.message(F.text == "شحن منتجات يدوي")
async def manual_start(m: Message, state: FSMContext):
    await m.answer("أرسل: الاسم | الفئة (العاب/تطبيقات) | السعر | المعرف | ملاحظات"); await state.set_state(ManualOrderFSM.waiting_details)

@router.message(ManualOrderFSM.waiting_details)
async def manual_make(m: Message, state: FSMContext):
    parts=[p.strip() for p in (m.text or "").split("|")]
    if len(parts)<4: return await m.answer("صيغة غير صحيحة.")
    name,cat,price_s,ident=parts[:4]; note=parts[4] if len(parts)>=5 else ""
    try: price=int(price_s)
    except: return await m.answer("السعر يجب أن يكون رقمًا.")
    async with SessionLocal() as s:
        r=await s.execute("SELECT id,balance FROM users WHERE tg_id=:tg", {"tg": m.from_user.id}); row=r.first()
        if row: uid,bal=row
        else:
            u=User(tg_id=m.from_user.id, username=m.from_user.username or ""); s.add(u); await s.flush(); uid,bal=u.id,0
        if bal<price: await s.commit(); return await m.answer(f"رصيد غير كافٍ. السعر: {price} — رصيدك: {bal}")
        o=Order(user_id=uid, category=cat, product_code=f"MANUAL-{name}", product_name=name, price=price, identifier=ident, status="pending_manual", note=note)
        s.add(o); await s.execute("UPDATE users SET balance=balance-:p WHERE id=:uid", {"p":price,"uid":uid}); await s.commit(); oid=o.id
    await notify_admins(m.bot, settings.admin_ids, f"طلب يدوي جديد 📝\\nالمنتج: {name}\\nالفئة: {cat}\\nالسعر: {price}\\nID: {ident}\\nملاحظات: {note}\\nرقم الطلب: {oid}")
    await m.answer(f"تم إنشاء طلبك اليدوي ✅\\nرقم الطلب: {oid}"); await state.clear()
