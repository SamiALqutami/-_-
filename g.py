import json
import logging
import random
import threading
from datetime import datetime
from html import escape
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

# =========================
# إعدادات أساسية
# =========================
TOKEN = "8649644274:AAFHuWnPoRSjVek117gJCdB-9noA2OHIfuI"
DATA_FILE = Path("bot_state.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("QuestBot")

# حماية بسيطة للبيانات في ملف JSON
state_lock = threading.Lock()

# =========================
# بيانات الذاكرة
# =========================
# الشكل:
# USERS[user_id] = {
#   "score": int,
#   "streak": int,
#   "missions_done": int,
#   "last_mission": str,
#   "active": bool,
#   "username": str,
# }
USERS: dict[str, dict] = {}

MISSIONS = [
    "اكتب جملة إيجابية عن نفسك في الملاحظات.",
    "أرسل رسالة لطيفة لشخص تعرفه.",
    "رتّب سطح مكتبك أو شاشة هاتفك خلال 2 دقيقة.",
    "اشرب كوب ماء الآن.",
    "اقرأ 5 أسطر من أي كتاب.",
    "خذ 10 أنفاس عميقة وركز على الهدوء.",
    "اكتب 3 أهداف صغيرة لليوم.",
    "احذف ملفًا غير مهم من جهازك.",
]

EMOJIS = ["🎯", "⚡", "🚀", "🧠", "✨", "🔥", "🌟"]

# =========================
# أدوات حفظ/تحميل البيانات
# =========================

def load_state() -> None:
    global USERS
    if not DATA_FILE.exists():
        USERS = {}
        return

    try:
        with DATA_FILE.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            USERS = raw
        else:
            USERS = {}
    except Exception as e:
        logger.exception("Failed to load state: %s", e)
        USERS = {}


def save_state() -> None:
    with state_lock:
        try:
            with DATA_FILE.open("w", encoding="utf-8") as f:
                json.dump(USERS, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.exception("Failed to save state: %s", e)


def get_user(user_id: int, username: str = "") -> dict:
    key = str(user_id)
    if key not in USERS:
        USERS[key] = {
            "score": 0,
            "streak": 0,
            "missions_done": 0,
            "last_mission": "",
            "active": True,
            "username": username,
            "created_at": datetime.utcnow().isoformat(),
        }
    else:
        if username:
            USERS[key]["username"] = username
        USERS[key]["active"] = True
    return USERS[key]


def build_main_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("🎯 مهمة جديدة", callback_data="new_mission")],
        [InlineKeyboardButton("✅ أنجزتها", callback_data="complete_mission")],
        [InlineKeyboardButton("⭐ إحصائي", callback_data="stats")],
        [InlineKeyboardButton("⏰ تذكير بعد 15 دقيقة", callback_data="remind_15")],
        [InlineKeyboardButton("🔄 إعادة تعيين", callback_data="reset")],
    ]
    return InlineKeyboardMarkup(buttons)


def pick_mission() -> str:
    return random.choice(MISSIONS)


def pick_emoji() -> str:
    return random.choice(EMOJIS)


def render_profile(user_id: int) -> str:
    user = USERS.get(str(user_id))
    if not user:
        return "لا توجد بيانات بعد. ابدأ بالأمر /start"

    username = escape(user.get("username") or "مستخدم")
    score = int(user.get("score", 0))
    streak = int(user.get("streak", 0))
    missions_done = int(user.get("missions_done", 0))
    last_mission = escape(user.get("last_mission") or "لا توجد مهمة بعد")

    return (
        f"<b>الملف الشخصي</b>\n"
        f"👤 الاسم: <code>{username}</code>\n"
        f"⭐ النقاط: <b>{score}</b>\n"
        f"🔥 السلسلة: <b>{streak}</b>\n"
        f"🎯 المهام المنجزة: <b>{missions_done}</b>\n"
        f"📝 آخر مهمة: {last_mission}"
    )


# =========================
# أوامر البوت
# =========================

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return

    profile = get_user(user.id, user.username or user.full_name)
    save_state()

    greeting = (
        f"{pick_emoji()} <b>مرحبًا {escape(user.full_name)}!</b>\n\n"
        f"هذا بوت تجربة قائم على فكرة <b>المهام اليومية</b>.\n"
        f"كل مهمة تنجزها تمنحك نقاطًا وسلسلة إنجاز.\n\n"
        f"ابدأ بمهمة جديدة أو افتح الإحصائيات."
    )

    await update.message.reply_text(
        greeting,
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return

    text = (
        "<b>الأوامر</b>\n"
        "/start - بدء البوت\n"
        "/mission - مهمة جديدة\n"
        "/score - عرض الإحصائيات\n"
        "/remind 15 - تذكير بعد عدد دقائق\n"
        "/reset - إعادة ضبط بياناتك\n\n"
        "يمكنك أيضًا استخدام الأزرار الموجودة أسفل الرسالة الرئيسية."
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def mission_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    user = get_user(update.effective_user.id, update.effective_user.username or update.effective_user.full_name)
    mission = pick_mission()
    user["last_mission"] = mission
    user["active"] = True
    save_state()

    await update.message.reply_text(
        f"{pick_emoji()} <b>مهمتك الجديدة:</b>\n\n{escape(mission)}\n\n"
        f"بعد التنفيذ اضغط <b>✅ أنجزتها</b> أو أرسل /score لمعرفة تقدمك.",
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def score_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    get_user(update.effective_user.id, update.effective_user.username or update.effective_user.full_name)
    save_state()
    await update.message.reply_text(
        render_profile(update.effective_user.id),
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def reset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    key = str(update.effective_user.id)
    if key in USERS:
        USERS[key] = {
            "score": 0,
            "streak": 0,
            "missions_done": 0,
            "last_mission": "",
            "active": True,
            "username": update.effective_user.username or update.effective_user.full_name,
            "created_at": datetime.utcnow().isoformat(),
        }
        save_state()

    await update.message.reply_text(
        "🔄 <b>تمت إعادة الضبط.</b>\nابدأ من جديد بـ /mission",
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def remind_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    minutes = 15
    if context.args:
        try:
            minutes = int(context.args[0])
        except ValueError:
            await update.message.reply_text("اكتب رقمًا صحيحًا مثل: /remind 15")
            return

    if minutes < 1 or minutes > 1440:
        await update.message.reply_text("اختر عدد دقائق بين 1 و 1440.")
        return

    if context.job_queue is None:
        await update.message.reply_text(
            "JobQueue غير متاح في هذه البيئة. ثبّت الحزمة الإضافية job-queue مع python-telegram-bot."
        )
        return

    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    username = update.effective_user.full_name
    get_user(user_id, update.effective_user.username or username)
    save_state()

    context.job_queue.run_once(
        remind_job,
        when=minutes * 60,
        chat_id=chat_id,
        data={"user_id": user_id, "username": username},
        name=f"reminder_{user_id}_{minutes}",
    )

    await update.message.reply_text(
        f"⏰ تم ضبط تذكير لك بعد <b>{minutes}</b> دقيقة.",
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


# =========================
# وظائف الأزرار
# =========================

async def remind_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    data = context.job.data or {}
    user_id = data.get("user_id")
    username = data.get("username", "مستخدم")
    if context.job.chat_id is None:
        return

    await context.bot.send_message(
        chat_id=context.job.chat_id,
        text=(
            f"{pick_emoji()} <b>تذكير صغير</b>\n\n"
            f"{escape(username)}، حان وقت العودة إلى المهمة أو طلب مهمة جديدة."
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=build_main_keyboard(),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.from_user:
        return

    await query.answer()
    user = get_user(query.from_user.id, query.from_user.username or query.from_user.full_name)
    data = query.data or ""

    if data == "new_mission":
        mission = pick_mission()
        user["last_mission"] = mission
        user["active"] = True
        save_state()
        await query.edit_message_text(
            f"{pick_emoji()} <b>مهمتك الجديدة:</b>\n\n{escape(mission)}\n\n"
            f"اضغط <b>✅ أنجزتها</b> بعد التنفيذ.",
            parse_mode=ParseMode.HTML,
            reply_markup=build_main_keyboard(),
        )
        return

    if data == "complete_mission":
        user["score"] = int(user.get("score", 0)) + random.randint(5, 12)
        user["streak"] = int(user.get("streak", 0)) + 1
        user["missions_done"] = int(user.get("missions_done", 0)) + 1
        save_state()

        await query.edit_message_text(
            f"🎉 <b>أحسنت!</b>\n\n"
            f"تمت إضافة النقاط بنجاح.\n"
            f"⭐ النقاط الحالية: <b>{user['score']}</b>\n"
            f"🔥 السلسلة: <b>{user['streak']}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=build_main_keyboard(),
        )
        return

    if data == "stats":
        await query.edit_message_text(
            render_profile(query.from_user.id),
            parse_mode=ParseMode.HTML,
            reply_markup=build_main_keyboard(),
        )
        return

    if data == "remind_15":
        if context.job_queue is not None:
            context.job_queue.run_once(
                remind_job,
                when=15 * 60,
                chat_id=query.message.chat_id if query.message else query.from_user.id,
                data={"user_id": query.from_user.id, "username": query.from_user.full_name},
                name=f"reminder_{query.from_user.id}_15",
            )
            await query.edit_message_text(
                "⏰ تم ضبط تذكير بعد 15 دقيقة.",
                parse_mode=ParseMode.HTML,
                reply_markup=build_main_keyboard(),
            )
        else:
            await query.edit_message_text(
                "JobQueue غير متاح في هذه البيئة.",
                parse_mode=ParseMode.HTML,
                reply_markup=build_main_keyboard(),
            )
        return

    if data == "reset":
        USERS[str(query.from_user.id)] = {
            "score": 0,
            "streak": 0,
            "missions_done": 0,
            "last_mission": "",
            "active": True,
            "username": query.from_user.username or query.from_user.full_name,
            "created_at": datetime.utcnow().isoformat(),
        }
        save_state()
        await query.edit_message_text(
            "🔄 <b>تمت إعادة الضبط.</b>\nابدأ من جديد بـ /mission",
            parse_mode=ParseMode.HTML,
            reply_markup=build_main_keyboard(),
        )
        return

    await query.edit_message_text(
        "تم استلام الضغط على الزر، لكن لا توجد عملية مرتبطة به.",
        reply_markup=build_main_keyboard(),
    )


# =========================
# تشغيل التطبيق
# =========================

def main() -> None:
    load_state()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("mission", mission_cmd))
    app.add_handler(CommandHandler("score", score_cmd))
    app.add_handler(CommandHandler("reset", reset_cmd))
    app.add_handler(CommandHandler("remind", remind_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))

    logger.info("🚀 بدء تشغيل QuestBot...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
