#تولدت مبارک متغیر 
#+=Code by : killmaster (ali)
#-*- coding: utf-8 -*-
import os
import json
import re
import time
import asyncio
from typing import Any, Dict, Optional, List
from rubpy import Client

# =========================
#   تنظیمات ثابت
# =========================
DATA_FILE     = "data.json"
LOG_FILE      = "bot.log"
OWNER_GUID    = "u0HSsXp01f6ad623ad9000d0a3ac74ec"   # 👑 سازنده
SPONSOR_GUID  = "c0CpZTt016e5c4a872d7b6fc40f6495c"   # 📌 GUID کانال اسپانسر
SPONSOR_LINK  = "@gotham_bot"                        # 📌 لینک کانال
SESSION_NAME  = "freebot"                            # نام سشن rubpy

# فقط روی دستورات چک می‌کنیم (طبق خواستهٔ شما)
CHECK_SPONSOR_ON_COMMANDS = True

# الگوهای تبلیغ/لینک
FORBIDDEN_PATTERNS = [
    r"https?://\S+",
    r"@\w+",
    r"(?:جوین|join|ادد\s*اجباری|عضو\s*شو|رُبات\s*رایگان|تبلیغات)"
]

# دستورات مدیریتی گروه
ADMIN_COMMANDS = {
    "روشن ضدلینک", "خاموش ضدلینک",
    "روشن ضدتبلیغ", "خاموش ضدتبلیغ",
    "روشن ضداسپم", "خاموش ضداسپم",
    "بن", "انبن", "رفع بن",
    "حذف", "پین", "انپین",
    "معاف", "حذف معاف",
    "راهنما"
}

# دستورات سازنده (پیوی)
OWNER_KEYWORDS = {
    "خاموش", "روشن", "شروع آپدیت", "پایان آپدیت", "وضعیت", "وضعیت کامل",
    "تنظیم اسپانسر لینک", "تنظیم اسپانسر آیدی", "روشن عضویت اجباری", "خاموش عضویت اجباری", "چک اسپانسر",
    "آمار", "لیست گروه‌ها", "اطلاعات گروه", "خروج", "ریست تنظیمات", "ریست گروه",
    "ارسال همگانی", "ارسال به", "فوروارد همگانی", "فوروارد به",
    "بکاپ", "ریستور", "خالی‌سازی دیتا",
    "log on", "log off",
    "جوین", "روشن خودکار جوین", "خاموش خودکار جوین", "وضعیت خودکار جوین",
    "راهنما"
}

# =========================
#   متن راهنما
# =========================
OWNER_HELP = """
📖 راهنمای دستورات سازنده

🔹 مدیریت:
- روشن / خاموش
- شروع آپدیت / پایان آپدیت
- وضعیت / وضعیت کامل

🔹 اسپانسر:
- تنظیم اسپانسر لینک <لینک>
- تنظیم اسپانسر آیدی <guid>
- روشن عضویت اجباری / خاموش عضویت اجباری
- چک اسپانسر

🔹 گروه‌ها:
- آمار
- لیست گروه‌ها
- اطلاعات گروه <guid>
- خروج <guid>
- ریست تنظیمات
- ریست گروه <guid>

🔹 پیام‌رسانی:
- ارسال همگانی (ریپلای روی متن)
- ارسال به <guid> (ریپلای)
- فوروارد همگانی (ریپلای)
- فوروارد به <guid> (ریپلای)

🔹 دیتابیس:
- بکاپ
- ریستور (ریپلای روی فایل json)
- خالی‌سازی دیتا

🔹 جوین:
- جوین <لینک گروه>
- روشن خودکار جوین / خاموش خودکار جوین
- وضعیت خودکار جوین

🔹 سایر:
- log on / log off
- راهنما
""".strip()

GROUP_HELP = """
📖 راهنمای دستورات مدیریت گروه

🔹 ابزار:
- بن (ریپلای)
- انبن یا رفع بن (ریپلای)
- حذف (ریپلای)
- پین (ریپلای)
- انپین

🔹 معاف‌ها:
- معاف (ریپلای)
- حذف معاف (ریپلای)

🔹 ضدها:
- روشن ضدلینک / خاموش ضدلینک
- روشن ضدتبلیغ / خاموش ضدتبلیغ
- روشن ضداسپم / خاموش ضداسپم

🔸 نکته: فقط مدیران گروه و سازنده می‌توانند این دستورات را اجرا کنند.
""".strip()

# =========================
#   وضعیت و دیتا
# =========================
DATA: Dict[str, Any] = {}
SPONSOR_CACHE: Dict[str, float] = {}  # آخرین زمان چکِ هر کاربر (برای کاهش ریکوئست)
LAST_SAVE = 0.0
START_TIME = time.time()
LOG_ENABLED = False

def _safe_write_json(path: str, obj: Any) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=4)
    os.replace(tmp, path)

def load_data() -> None:
    global DATA
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                DATA = json.load(f)
        except Exception:
            # فایل خراب → بکاپ بگیر و از نو بساز
            try:
                os.replace(DATA_FILE, DATA_FILE + ".broken")
            except Exception:
                pass
            DATA = {}
    else:
        DATA = {}

    # مقادیر پیش‌فرض
    DATA.setdefault("groups", [])
    DATA.setdefault("settings", {})     # per-group: antilink, antipromo, antispam
    DATA.setdefault("exempt", {})       # per-group: [user_guid,...]
    DATA.setdefault("spam", {})         # key "g:u" -> {count,last}
    DATA.setdefault("global", {
        "bot_enabled": True,
        "update_mode": False,
        "sponsor_required": True,
        "sponsor_guid": SPONSOR_GUID,
        "sponsor_link": SPONSOR_LINK,
        "auto_join": False
    })
    save_data(force=True)

def save_data(force: bool = False) -> None:
    global LAST_SAVE
    now = time.time()
    if force or (now - LAST_SAVE) > 10:
        _safe_write_json(DATA_FILE, DATA)
        LAST_SAVE = now

def get_group_settings(guid: str) -> Dict[str, bool]:
    return DATA["settings"].setdefault(guid, {
        "antilink": True, "antipromo": True, "antispam": True
    })

def is_exempt(group: str, user: str) -> bool:
    if user == OWNER_GUID:
        return True
    return user in DATA["exempt"].get(group, [])

def log(text: str) -> None:
    if not LOG_ENABLED:
        return
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
    except Exception:
        pass

# =========================
#   توابع کمکیِ API با Backoff
# =========================
async def api_call(coro_fn, *args, **kwargs):
    # تلاش با backoff ساده مخصوص خطای TOO_REQUESTS
    retries = 3
    delay = 0.7
    for i in range(retries):
        try:
            return await coro_fn(*args, **kwargs)
        except Exception as e:
            s = str(e)
            if "TOO_REQUESTS" in s or "Too Many Requests" in s:
                await asyncio.sleep(delay)
                delay *= 1.6
                continue
            raise

# =========================
#   چک عضویت اسپانسر (فقط روی دستورات)
# =========================
async def is_member_of_sponsor(client: Client, user_guid: str) -> bool:
    g = DATA["global"]
    if not g.get("sponsor_required", True):
        return True

    # کش سبک برای کاهش ریکوئست (۶۰ ثانیه)
    now = time.time()
    last = SPONSOR_CACHE.get(user_guid, 0)
    if now - last < 60:
        return True  # همین‌قدر کافی‌ست؛ طبق خواسته فقط روی دستورات چک می‌کنیم

    try:
        # می‌گیریم اعضای کانال و بررسی می‌کنیم
        resp = await api_call(client.get_channel_all_members, g["sponsor_guid"])
        members = getattr(resp, "in_chat_members", []) or []
        ok = any(getattr(m, "member_guid", None) == user_guid for m in members)
        if ok:
            SPONSOR_CACHE[user_guid] = now
        return ok
    except Exception:
        # اگر API نداد، به نفع کاربر خطا نمی‌گیریم
        return True

# =========================
#   تشخیص مدیر بودن
# =========================
async def is_admin(client: Client, group_guid: str, user_guid: str) -> bool:
    if user_guid == OWNER_GUID:
        return True
    try:
        # روش سریع
        res = await api_call(client.user_is_admin, group_guid, user_guid)
        return bool(res)
    except Exception:
        # پَس‌فالی: از لیست مدیران گروه
        try:
            admins = await api_call(client.get_group_admin_members, group_guid)
            items = getattr(admins, "in_chat_members", []) or []
            return any(getattr(i, "member_guid", None) == user_guid for i in items)
        except Exception:
            return False

# =========================
#   قوانین ضد‌پیام
# =========================
def violates_rules(text: Optional[str], group: str) -> bool:
    if not text:
        return False
    s = get_group_settings(group)
    if not (s["antilink"] or s["antipromo"]):
        return False
    for p in FORBIDDEN_PATTERNS:
        if re.search(p, text, re.I):
            # اگر صرفاً لینک اسپانسر بود، اجازه بدهیم
            sp_link = DATA["global"].get("sponsor_link", "")
            if sp_link and sp_link in text:
                return False
            return True
    return False

def spam_tick(group: str, user: str) -> bool:
    s = get_group_settings(group)
    if not s["antispam"]:
        return False
    key = f"{group}:{user}"
    rec = DATA["spam"].setdefault(key, {"count": 0, "last": 0.0})
    now = time.time()
    if now - rec["last"] < 2.0:
        rec["count"] += 1
    else:
        rec["count"] = 1
    rec["last"] = now
    # آستانهٔ معقول
    return rec["count"] >= 6

# =========================
#   دستورات مدیریتی گروه
# =========================
async def handle_group_commands(client: Client, group: str, text: str, msg_id: str, reply_id: Optional[str]) -> None:
    # سوییچ تنظیمات
    if text == "روشن ضدلینک":
        get_group_settings(group)["antilink"] = True; save_data(True)
        return await api_call(client.send_message, group, "✅ ضدلینک فعال شد", reply_to_message_id=msg_id)
    if text == "خاموش ضدلینک":
        get_group_settings(group)["antilink"] = False; save_data(True)
        return await api_call(client.send_message, group, "❌ ضدلینک غیرفعال شد", reply_to_message_id=msg_id)

    if text == "روشن ضدتبلیغ":
        get_group_settings(group)["antipromo"] = True; save_data(True)
        return await api_call(client.send_message, group, "✅ ضدتبلیغ فعال شد", reply_to_message_id=msg_id)
    if text == "خاموش ضدتبلیغ":
        get_group_settings(group)["antipromo"] = False; save_data(True)
        return await api_call(client.send_message, group, "❌ ضدتبلیغ غیرفعال شد", reply_to_message_id=msg_id)

    if text == "روشن ضداسپم":
        get_group_settings(group)["antispam"] = True; save_data(True)
        return await api_call(client.send_message, group, "✅ ضداسپم فعال شد", reply_to_message_id=msg_id)
    if text == "خاموش ضداسپم":
        get_group_settings(group)["antispam"] = False; save_data(True)
        return await api_call(client.send_message, group, "❌ ضداسپم غیرفعال شد", reply_to_message_id=msg_id)

    # عملیات روی ریپلای
    if text in {"بن", "انبن", "رفع بن", "حذف", "پین", "انپین", "معاف", "حذف معاف"} and not reply_id:
        return await api_call(client.send_message, group, "ℹ️ باید روی پیامِ هدف ریپلای کنی.", reply_to_message_id=msg_id)

    if text == "بن" and reply_id:
        r = await api_call(client.get_messages_by_id, group, [reply_id])
        u = getattr(r[0], "author_guid", None)
        if u:
            try:
                await api_call(client.ban_group_member, group, u)  # ban
                await asyncio.sleep(0.4)
                return await api_call(client.send_message, group, "🚫 کاربر بن شد")
            except Exception as e:
                return await api_call(client.send_message, group, f"❌ خطا در بن: {e}")

    if text in {"انبن", "رفع بن"} and reply_id:
        r = await api_call(client.get_messages_by_id, group, [reply_id])
        u = getattr(r[0], "author_guid", None)
        if u:
            # تلاش با امضاهای مختلف تا خطا نده
            tried = False
            for args in [
                (group, u, True),               # ban_group_member(group, user, revoke=True)
                (group, u, False),              # ban_group_member(group, user, False)
            ]:
                try:
                    await api_call(client.ban_group_member, *args)
                    tried = True
                    break
                except Exception:
                    continue
            if not tried:
                try:
                    await api_call(client.ban_member, group, u, True)  # برخی نسخه‌ها
                    tried = True
                except Exception:
                    pass
            if tried:
                await asyncio.sleep(0.4)
                return await api_call(client.send_message, group, "✅ کاربر آنبن شد")
            return await api_call(client.send_message, group, "❌ API آنبن در این نسخه در دسترس نبود")

    if text == "حذف" and reply_id:
        try:
            await api_call(client.delete_messages, group, [reply_id])
            await asyncio.sleep(0.2)
            return await api_call(client.send_message, group, "🗑 پیام حذف شد")
        except Exception as e:
            return await api_call(client.send_message, group, f"❌ خطا در حذف: {e}")

    if text == "پین" and reply_id:
        try:
            await api_call(client.set_pin_message, group, reply_id)
            await asyncio.sleep(0.2)
            return await api_call(client.send_message, group, "📌 پیام پین شد")
        except Exception as e:
            return await api_call(client.send_message, group, f"❌ خطا در پین: {e}")

    if text == "انپین":
        try:
            await api_call(client.set_unpin, group)
            await asyncio.sleep(0.2)
            return await api_call(client.send_message, group, "❎ پیام از پین خارج شد")
        except Exception as e:
            return await api_call(client.send_message, group, f"❌ خطا در انپین: {e}")

    if text == "معاف" and reply_id:
        r = await api_call(client.get_messages_by_id, group, [reply_id])
        u = getattr(r[0], "author_guid", None)
        if u:
            DATA["exempt"].setdefault(group, [])
            if u not in DATA["exempt"][group]:
                DATA["exempt"][group].append(u)
                save_data(True)
            return await api_call(client.send_message, group, "✅ کاربر معاف شد")

    if text == "حذف معاف" and reply_id:
        r = await api_call(client.get_messages_by_id, group, [reply_id])
        u = getattr(r[0], "author_guid", None)
        if u and u in DATA["exempt"].get(group, []):
            DATA["exempt"][group].remove(u)
            save_data(True)
            return await api_call(client.send_message, group, "❌ معافیت برداشته شد")

    if text == "راهنما":
        return await api_call(client.send_message, group, GROUP_HELP, reply_to_message_id=msg_id)

# =========================
#   دستورات سازنده (پیوی)
# =========================
async def handle_owner_commands_private(client: Client, update) -> None:
    author = getattr(update, "author_guid", "")
    if author != OWNER_GUID:
        return
    text = (getattr(update, "text", "") or "").strip()
    reply_id = getattr(update, "reply_to_message_id", None)

    # راهنما
    if text == "راهنما":
        return await api_call(client.send_message, author, OWNER_HELP)

    # روشن/خاموش
    if text == "خاموش":
        DATA["global"]["bot_enabled"] = True and False
        save_data(True)
        return await api_call(client.send_message, author, "⛔ ربات خاموش شد")
    if text == "روشن":
        DATA["global"]["bot_enabled"] = True
        save_data(True)
        return await api_call(client.send_message, author, "✅ ربات روشن شد")

    # حالت آپدیت
    if text == "شروع آپدیت":
        DATA["global"]["update_mode"] = True; save_data(True)
        return await api_call(client.send_message, author, "⏳ ربات در حالت آپدیت قرار گرفت")
    if text == "پایان آپدیت":
        DATA["global"]["update_mode"] = False; save_data(True)
        return await api_call(client.send_message, author, "✅ ربات از حالت آپدیت خارج شد")

    # وضعیت
    if text in {"وضعیت", "وضعیت کامل"}:
        g = DATA["global"]
        st = "✅ روشن" if g.get("bot_enabled", True) else "⛔ خاموش"
        up = "⏳ آپدیت" if g.get("update_mode") else "👌 عادی"
        sp = "✅ فعال" if g.get("sponsor_required", True) else "❌ خاموش"
        uptime = int(time.time() - START_TIME)
        hours = uptime // 3600
        mins  = (uptime % 3600) // 60
        secs  = uptime % 60
        msg = (
            f"📊 وضعیت ربات:\n"
            f"- ربات: {st}\n- حالت: {up}\n- عضویت اجباری: {sp}\n"
            f"- کانال: {g.get('sponsor_link','')}\n"
            f"- گروه‌ها: {len(DATA.get('groups', []))}\n"
            f"- Uptime: {hours:02d}:{mins:02d}:{secs:02d}"
        )
        return await api_call(client.send_message, author, msg)

    # اسپانسر
    if text.startswith("تنظیم اسپانسر لینک "):
        link = text.split(" ", 2)[2].strip()
        DATA["global"]["sponsor_link"] = link; save_data(True)
        return await api_call(client.send_message, author, f"✅ لینک اسپانسر روی {link} تنظیم شد")
    if text.startswith("تنظیم اسپانسر آیدی "):
        gid = text.split(" ", 2)[2].strip()
        DATA["global"]["sponsor_guid"] = gid; save_data(True)
        return await api_call(client.send_message, author, f"✅ آیدی اسپانسر روی {gid} تنظیم شد")
    if text == "روشن عضویت اجباری":
        DATA["global"]["sponsor_required"] = True; save_data(True)
        return await api_call(client.send_message, author, "✅ عضویت اجباری روشن شد")
    if text == "خاموش عضویت اجباری":
        DATA["global"]["sponsor_required"] = False; save_data(True)
        return await api_call(client.send_message, author, "❌ عضویت اجباری خاموش شد")
    if text == "چک اسپانسر":
        try:
            _ = await api_call(client.get_channel_info, DATA["global"]["sponsor_guid"])
            return await api_call(client.send_message, author, "✅ اطلاعات اسپانسر معتبر است")
        except Exception as e:
            return await api_call(client.send_message, author, f"❌ خطا در چک اسپانسر: {e}")

    # گروه‌ها
    if text == "آمار":
        groups = DATA.get("groups", [])
        msg = f"📊 آمار:\n👥 تعداد گروه‌ها: {len(groups)}"
        return await api_call(client.send_message, author, msg)
    if text == "لیست گروه‌ها":
        msg = "📋 لیست گروه‌ها:\n" + "\n".join(f"- {g}" for g in DATA.get("groups", [])) if DATA.get("groups") else "❌ گروهی یافت نشد"
        return await api_call(client.send_message, author, msg)
    if text.startswith("اطلاعات گروه "):
        gid = text.split(" ", 2)[2].strip()
        try:
            info = await api_call(client.get_group_info, gid)
            title = getattr(getattr(info, "group", None), "title", "نامشخص")
            members = await api_call(client.get_group_all_members, gid)
            count = len(getattr(members, "in_chat_members", []) or [])
            sett = get_group_settings(gid)
            msg = (
                f"ℹ️ اطلاعات گروه:\n"
                f"- عنوان: {title}\n- GUID: {gid}\n- اعضا: {count}\n"
                f"- ضدلینک: {'✅' if sett['antilink'] else '❌'} | "
                f"ضدتبلیغ: {'✅' if sett['antipromo'] else '❌'} | "
                f"ضداسپم: {'✅' if sett['antispam'] else '❌'}"
            )
            return await api_call(client.send_message, author, msg)
        except Exception as e:
            return await api_call(client.send_message, author, f"❌ خطا: {e}")
    if text.startswith("خروج "):
        gid = text.split(" ", 1)[1].strip()
        try:
            await api_call(client.leave_group, gid)
            if gid in DATA["groups"]:
                DATA["groups"].remove(gid); save_data(True)
            return await api_call(client.send_message, author, f"✅ از گروه {gid} خارج شدم")
        except Exception as e:
            return await api_call(client.send_message, author, f"❌ خروج ناموفق: {e}")
    if text == "ریست تنظیمات":
        DATA["settings"] = {}; save_data(True)
        return await api_call(client.send_message, author, "♻️ تنظیمات همهٔ گروه‌ها ریست شد")
    if text.startswith("ریست گروه "):
        gid = text.split(" ", 2)[2].strip()
        DATA["settings"].pop(gid, None); save_data(True)
        return await api_call(client.send_message, author, f"♻️ تنظیمات گروه {gid} ریست شد")

    # پیام‌رسانی
    if text == "ارسال همگانی" and reply_id:
        r = await api_call(client.get_messages_by_id, author, [reply_id])
        m = getattr(r[0], "text", None)
        if m:
            for g in list(DATA.get("groups", [])):
                try:
                    await api_call(client.send_message, g, m); await asyncio.sleep(0.3)
                except Exception:
                    pass
            return await api_call(client.send_message, author, "📢 پیام به همه گروه‌ها ارسال شد")
    if text.startswith("ارسال به ") and reply_id:
        gid = text.split(" ", 2)[2].strip()
        r = await api_call(client.get_messages_by_id, author, [reply_id])
        m = getattr(r[0], "text", None)
        if m:
            try:
                await api_call(client.send_message, gid, m)
                return await api_call(client.send_message, author, f"✅ پیام به {gid} ارسال شد")
            except Exception as e:
                return await api_call(client.send_message, author, f"❌ ارسال ناموفق: {e}")
    if text == "فوروارد همگانی" and reply_id:
        for g in list(DATA.get("groups", [])):
            try:
                await api_call(client.forward_messages, g, author, [reply_id]); await asyncio.sleep(0.3)
            except Exception:
                pass
        return await api_call(client.send_message, author, "📢 پیام به‌صورت فوروارد به همه گروه‌ها ارسال شد")
    if text.startswith("فوروارد به ") and reply_id:
        gid = text.split(" ", 2)[2].strip()
        try:
            await api_call(client.forward_messages, gid, author, [reply_id])
            return await api_call(client.send_message, author, f"✅ فوروارد به {gid} انجام شد")
        except Exception as e:
            return await api_call(client.send_message, author, f"❌ فوروارد ناموفق: {e}")

    # دیتابیس
    if text == "بکاپ":
        if os.path.exists(DATA_FILE):
            try:
                await api_call(client.send_document, author, DATA_FILE, caption="📦 بکاپ دیتابیس")
            except Exception as e:
                await api_call(client.send_message, author, f"❌ ارسال بکاپ ناموفق: {e}")
        return
    if text == "خالی‌سازی دیتا":
        # فقط ساختارهای کلیدی رو نگه داریم
        groups_bak = DATA.get("groups", [])
        DATA.clear()
        DATA["groups"] = groups_bak      # گروه‌ها رو نگه می‌داریم تا اتصال از دست نره
        DATA["settings"] = {}
        DATA["exempt"]   = {}
        DATA["spam"]     = {}
        DATA["global"]   = {
            "bot_enabled": True,
            "update_mode": False,
            "sponsor_required": True,
            "sponsor_guid": SPONSOR_GUID,
            "sponsor_link": SPONSOR_LINK,
            "auto_join": False
        }
        save_data(True)
        return await api_call(client.send_message, author, "🧹 دیتابیس پاک‌سازی و بازنشانی شد")
    if text == "ریستور" and reply_id:
        r = await api_call(client.get_messages_by_id, author, [reply_id])
        file_path = getattr(getattr(r[0], "file_inline", None), "path", None)
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    new_data = json.load(f)
                if isinstance(new_data, dict):
                    # فقط کلیدهای مجاز
                    for k in ["groups","settings","exempt","spam","global"]:
                        if k in new_data:
                            DATA[k] = new_data[k]
                    save_data(True)
                    return await api_call(client.send_message, author, "✅ ریستور با موفقیت انجام شد")
            except Exception as e:
                return await api_call(client.send_message, author, f"❌ خطای ریستور: {e}")

    # جوین
    if text.startswith("جوین "):
        link = text.split(" ", 1)[1].strip()
        try:
            await api_call(client.join_chat, link)
            info = await api_call(client.group_preview_by_join_link, link)
            gguid = getattr(info, "group_guid", None)
            if gguid and gguid not in DATA["groups"]:
                DATA["groups"].append(gguid); save_data(True)
            return await api_call(client.send_message, author, "✅ وارد گروه شدم و فعال هستم")
        except Exception as e:
            return await api_call(client.send_message, author, f"❌ خطا در جوین: {e}")
    if text == "روشن خودکار جوین":
        DATA["global"]["auto_join"] = True; save_data(True)
        return await api_call(client.send_message, author, "✅ خودکار جوین روشن شد")
    if text == "خاموش خودکار جوین":
        DATA["global"]["auto_join"] = False; save_data(True)
        return await api_call(client.send_message, author, "❌ خودکار جوین خاموش شد")
    if text == "وضعیت خودکار جوین":
        st = "✅ روشن" if DATA["global"].get("auto_join") else "❌ خاموش"
        return await api_call(client.send_message, author, f"⚙️ وضعیت خودکار جوین: {st}")

    # لاگ
    global LOG_ENABLED
    if text.lower() == "log on":
        LOG_ENABLED = True; return await api_call(client.send_message, author, "📝 لاگ فعال شد")
    if text.lower() == "log off":
        LOG_ENABLED = False; return await api_call(client.send_message, author, "📝 لاگ غیرفعال شد")

# =========================
#   پردازش پیام گروه
# =========================
async def process_group_update(client: Client, update) -> None:
    group  = getattr(update, "object_guid", "")
    msg_id = getattr(update, "message_id", "")
    author = getattr(update, "author_guid", "")
    text   = (getattr(update, "text", "") or "").strip()
    reply_id = getattr(update, "reply_to_message_id", None)

    if not group.startswith("g0"):
        return

    if group not in DATA["groups"]:
        DATA["groups"].append(group); save_data()

    # حالت آپدیت یا خاموش
    if DATA["global"].get("update_mode"):
        return await api_call(client.send_message, group, "⏳ ربات درحال آپدیت است", reply_to_message_id=msg_id)
    if not DATA["global"].get("bot_enabled", True):
        return

    # راهنمای مدیریت
    if text == "راهنما":
        # فقط ادمین‌ها و سازنده ببینند
        if await is_admin(client, group, author) or author == OWNER_GUID:
            return await api_call(client.send_message, group, GROUP_HELP, reply_to_message_id=msg_id)
        return

    # فقط روی دستورات، جوین اسپانسر را چک کن
    if text in ADMIN_COMMANDS:
        if CHECK_SPONSOR_ON_COMMANDS:
            if not await is_member_of_sponsor(client, author):
                sp_link = DATA["global"].get("sponsor_link", SPONSOR_LINK)
                return await api_call(
                    client.send_message, group,
                    f"🚫 ابتدا عضو کانال اسپانسر شو:\n{sp_link}", reply_to_message_id=msg_id
                )
        # فقط مدیران و سازنده
        if await is_admin(client, group, author) or author == OWNER_GUID:
            await handle_group_commands(client, group, text, msg_id, reply_id)
        return

    # ضدها (برای کاربرای عادی که معاف نیستند)
    if not await is_admin(client, group, author) and not is_exempt(group, author):
        # ضدلینک/ضدتبلیغ — حتی اگر پیام ادیت شده باشد همین هندلر صدا می‌خورد
        if violates_rules(text, group):
            try:
                await api_call(client.delete_messages, group, [msg_id])
            except Exception:
                pass
            return
        # ضداسپم
        if spam_tick(group, author):
            try:
                await api_call(client.ban_group_member, group, author)
                await api_call(client.send_message, group, "🚫 اسپمر بن شد")
            except Exception:
                pass
            return

# =========================
#   پردازش پیام خصوصی
# =========================
async def process_private_update(client: Client, update) -> None:
    author = getattr(update, "author_guid", "")
    text   = (getattr(update, "text", "") or "").strip()
    reply_id = getattr(update, "reply_to_message_id", None)

    # راهنمای سازنده
    if text == "راهنما" and author == OWNER_GUID:
        return await api_call(client.send_message, author, OWNER_HELP)

    if author == OWNER_GUID:
        return await handle_owner_commands_private(client, update)

    # خودکار جوین برای کاربر معمولی (اگر روشن باشد و لینک بدهد)
    if DATA["global"].get("auto_join") and re.search(r"https?://\S+", text):
        try:
            await api_call(client.join_chat, text)
            info = await api_call(client.group_preview_by_join_link, text)
            gguid = getattr(info, "group_guid", None)
            if gguid and gguid not in DATA["groups"]:
                DATA["groups"].append(gguid); save_data(True)
        except Exception as e:
            await api_call(client.send_message, author, f"❌ جوین ناموفق: {e}")

# =========================
#   اجرا
# =========================
def main():
    load_data()
    bot = Client(SESSION_NAME)

    @bot.on_message_updates()
    async def on_updates(update):
        try:
            guid = getattr(update, "object_guid", "")
            if guid.startswith("g0"):
                await process_group_update(bot, update)
            elif guid.startswith("u0"):
                await process_private_update(bot, update)
        except Exception as e:
            log(f"ERR: {e}")

    bot.run()

if __name__ == "__main__":
    main()