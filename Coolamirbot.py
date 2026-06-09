import logging
import re
from datetime import datetime, timedelta
from functools import wraps
import jdatetime

from telegram import (
    Update, ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, CallbackQueryHandler
)
from telegram.constants import ParseMode

BOT_TOKEN = "8814443641:AAH3Y9Mz1OPtLzkZFa_5z5E383h98Y8QRJg"
ADMIN_IDS = [6345432085]

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

warnings = {}
muted_users = {}
flood_count = {}
custom_titles = {}
antilink_groups = set()
antiflood_groups = set()

def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        chat = update.effective_chat
        member = await chat.get_member(user.id)
        if member.status not in ("administrator", "creator") and user.id not in ADMIN_IDS:
            await update.message.reply_text("❌ این دستور فقط برای ادمین‌هاست.")
            return
        return await func(update, context)
    return wrapper

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 سلام! من ربات مدیریت گروه هستم.\nبرای دیدن همه دستورات /help را بفرستید.")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """
🤖 *دستورات ربات*

👑 *مدیریت:*
/ban @user — بن دائمی
/unban @user — رفع بن
/kick @user — اخراج
/mute @user [دقیقه] — سکوت
/unmute @user — رفع سکوت
/warn @user [دلیل] — اخطار
/warns @user — نمایش اخطارها
/resetwarns @user — ریست اخطارها

🏷️ /title @user [عنوان] — لقب
📌 /pin — پین پیام
📌 /unpin — آنپین
🔒 /lock — قفل گروه
🔓 /unlock — آنلاک
🗑️ /purge [تعداد] — حذف پیام‌ها

📊 /stats — آمار گروه
📅 /date — تاریخ شمسی
🆔 /id — آیدی شما
👤 /info @user — اطلاعات کاربر
🔗 /antilink on/off
🌊 /antiflood on/off
"""
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def get_target_user(update, context):
    if update.message.reply_to_message:
        return update.message.reply_to_message.from_user
    if context.args:
        username = context.args[0].replace("@", "")
        try:
            return await context.bot.get_chat(username)
        except:
            await update.message.reply_text("❌ کاربر پیدا نشد.")
            return None
    await update.message.reply_text("❌ ریپلای بزنید یا @username وارد کنید.")
    return None

@admin_only
async def ban(update, context):
    target = await get_target_user(update, context)
    if not target: return
    await update.effective_chat.ban_member(target.id)
    await update.message.reply_text(f"🚫 {target.mention_html()} بن شد.", parse_mode=ParseMode.HTML)

@admin_only
async def unban(update, context):
    target = await get_target_user(update, context)
    if not target: return
    await update.effective_chat.unban_member(target.id)
    await update.message.reply_text(f"✅ {target.mention_html()} آنبن شد.", parse_mode=ParseMode.HTML)

@admin_only
async def kick(update, context):
    target = await get_target_user(update, context)
    if not target: return
    await update.effective_chat.ban_member(target.id)
    await update.effective_chat.unban_member(target.id)
    await update.message.reply_text(f"👢 {target.mention_html()} اخراج شد.", parse_mode=ParseMode.HTML)

@admin_only
async def mute(update, context):
    target = await get_target_user(update, context)
    if not target: return
    minutes = int(context.args[1]) if len(context.args) > 1 and context.args[1].isdigit() else 60
    until = datetime.now() + timedelta(minutes=minutes)
    await update.effective_chat.restrict_member(target.id, ChatPermissions(can_send_messages=False), until_date=until)
    await update.message.reply_text(f"🔇 {target.mention_html()} {minutes} دقیقه سکوت شد.", parse_mode=ParseMode.HTML)

@admin_only
async def unmute(update, context):
    target = await get_target_user(update, context)
    if not target: return
    await update.effective_chat.restrict_member(target.id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
    await update.message.reply_text(f"🔊 سکوت {target.mention_html()} برداشته شد.", parse_mode=ParseMode.HTML)

@admin_only
async def warn(update, context):
    target = await get_target_user(update, context)
    if not target: return
    chat_id = update.effective_chat.id
    reason = " ".join(context.args[1:]) if len(context.args) > 1 else "بدون دلیل"
    if chat_id not in warnings: warnings[chat_id] = {}
    warnings[chat_id][target.id] = warnings[chat_id].get(target.id, 0) + 1
    count = warnings[chat_id][target.id]
    text = f"⚠️ {target.mention_html()} اخطار گرفت! ({count}/3)\nدلیل: {reason}"
    if count >= 3:
        await update.effective_chat.ban_member(target.id)
        text += "\n\n🚫 بعد از 3 اخطار بن شد!"
        warnings[chat_id][target.id] = 0
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)

async def warns_cmd(update, context):
    target = await get_target_user(update, context)
    if not target: return
    count = warnings.get(update.effective_chat.id, {}).get(target.id, 0)
    await update.message.reply_text(f"📋 {target.mention_html()} — {count}/3 اخطار", parse_mode=ParseMode.HTML)

@admin_only
async def resetwarns(update, context):
    target = await get_target_user(update, context)
    if not target: return
    chat_id = update.effective_chat.id
    if chat_id in warnings and target.id in warnings[chat_id]:
        warnings[chat_id][target.id] = 0
    await update.message.reply_text(f"✅ اخطارهای {target.mention_html()} ریست شد.", parse_mode=ParseMode.HTML)

@admin_only
async def set_title(update, context):
    target = await get_target_user(update, context)
    if not target: return
    title = " ".join(context.args[1:]) if len(context.args) > 1 else ""
    if not title:
        await update.message.reply_text("❌ مثال: /title @user پادشاه گروه")
        return
    try:
        await update.effective_chat.set_administrator_custom_title(target.id, title)
    except:
        pass
    chat_id = update.effective_chat.id
    if chat_id not in custom_titles: custom_titles[chat_id] = {}
    custom_titles[chat_id][target.id] = title
    await update.message.reply_text(f"🏷️ لقب {target.mention_html()} → «{title}»", parse_mode=ParseMode.HTML)

async def date_cmd(update, context):
    now = datetime.now()
    jalali = jdatetime.datetime.fromgregorian(datetime=now)
    months_fa = ["فروردین","اردیبهشت","خرداد","تیر","مرداد","شهریور","مهر","آبان","آذر","دی","بهمن","اسفند"]
    days_fa = ["دوشنبه","سه‌شنبه","چهارشنبه","پنج‌شنبه","جمعه","شنبه","یکشنبه"]
    text = (f"📅 *تاریخ امروز*\n\n"
            f"🇮🇷 شمسی: {jalali.day} {months_fa[jalali.month-1]} {jalali.year}\n"
            f"🌍 میلادی: {now.strftime('%d %B %Y')}\n"
            f"📆 روز: {days_fa[now.weekday()]}\n"
            f"🕐 ساعت: {now.strftime('%H:%M:%S')}")
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def stats(update, context):
    chat = update.effective_chat
    count = await chat.get_member_count()
    await update.message.reply_text(f"📊 *آمار {chat.title}*\n\n👥 اعضا: {count}\n🆔 آیدی: `{chat.id}`", parse_mode=ParseMode.MARKDOWN)

async def id_cmd(update, context):
    user = update.effective_user
    chat = update.effective_chat
    await update.message.reply_text(f"👤 آیدی شما: `{user.id}`\n💬 آیدی گروه: `{chat.id}`", parse_mode=ParseMode.MARKDOWN)

async def info(update, context):
    target = await get_target_user(update, context)
    if not target: target = update.effective_user
    chat = update.effective_chat
    member = await chat.get_member(target.id)
    status_map = {"creator":"👑 سازنده","administrator":"🛡️ ادمین","member":"👤 عضو","restricted":"⚠️ محدود","left":"🚪 خارج","kicked":"🚫 بن"}
    title = custom_titles.get(chat.id, {}).get(target.id, "ندارد")
    warn_count = warnings.get(chat.id, {}).get(target.id, 0)
    await update.message.reply_text(
        f"👤 *اطلاعات کاربر*\n\n📛 نام: {target.full_name}\n🔖 یوزر: @{target.username or 'ندارد'}\n🆔 آیدی: `{target.id}`\n📌 وضعیت: {status_map.get(member.status, member.status)}\n🏷️ لقب: {title}\n⚠️ اخطار: {warn_count}/3",
        parse_mode=ParseMode.MARKDOWN)

@admin_only
async def pin(update, context):
    if update.message.reply_to_message:
        await update.message.reply_to_message.pin()
        await update.message.reply_text("📌 پین شد.")
    else:
        await update.message.reply_text("❌ روی پیام ریپلای بزنید.")

@admin_only
async def unpin(update, context):
    await update.effective_chat.unpin_all_messages()
    await update.message.reply_text("📌 همه پین‌ها برداشته شد.")

@admin_only
async def lock(update, context):
    await update.effective_chat.set_permissions(ChatPermissions(can_send_messages=False))
    await update.message.reply_text("🔒 گروه قفل شد.")

@admin_only
async def unlock(update, context):
    await update.effective_chat.set_permissions(ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
    await update.message.reply_text("🔓 گروه آنلاک شد.")

@admin_only
async def purge(update, context):
    import asyncio
    count = int(context.args[0]) if context.args and context.args[0].isdigit() else 10
    count = min(count, 100)
    msg_id = update.message.message_id
    for i in range(msg_id, msg_id - count - 1, -1):
        try:
            await context.bot.delete_message(update.effective_chat.id, i)
        except: pass
    confirm = await update.effective_chat.send_message(f"🗑️ {count} پیام حذف شد.")
    await asyncio.sleep(3)
    await confirm.delete()

async def welcome(update, context):
    for member in update.message.new_chat_members:
        if member.is_bot: continue
        jalali = jdatetime.datetime.now()
        months_fa = ["فروردین","اردیبهشت","خرداد","تیر","مرداد","شهریور","مهر","آبان","آذر","دی","بهمن","اسفند"]
        keyboard = [[InlineKeyboardButton("📋 قوانین گروه", callback_data="rules")]]
        await update.message.reply_text(
            f"🎉 خوش اومدی {member.mention_html()}!\n📅 {jalali.day} {months_fa[jalali.month-1]} {jalali.year}\nلطفاً قوانین گروه را بخوان 👇",
            parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(keyboard))

async def farewell(update, context):
    member = update.message.left_chat_member
    if member and not member.is_bot:
        await update.message.reply_text(f"👋 {member.mention_html()} گروه را ترک کرد.", parse_mode=ParseMode.HTML)

@admin_only
async def antilink_cmd(update, context):
    chat_id = update.effective_chat.id
    mode = context.args[0].lower() if context.args else "on"
    if mode == "on":
        antilink_groups.add(chat_id)
        await update.message.reply_text("🔗 آنتی‌لینک روشن شد.")
    else:
        antilink_groups.discard(chat_id)
        await update.message.reply_text("🔗 آنتی‌لینک خاموش شد.")

@admin_only
async def antiflood_cmd(update, context):
    chat_id = update.effective_chat.id
    mode = context.args[0].lower() if context.args else "on"
    if mode == "on":
        antiflood_groups.add(chat_id)
        await update.message.reply_text("🌊 آنتی‌فلاد روشن شد.")
    else:
        antiflood_groups.discard(chat_id)
        await update.message.reply_text("🌊 آنتی‌فلاد خاموش شد.")

async def filter_messages(update, context):
    message = update.message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not user: return
    member = await chat.get_member(user.id)
    if member.status in ("administrator", "creator"): return
    chat_id = chat.id
    if chat_id in antilink_groups:
        url_pattern = re.compile(r'(https?://\S+|t\.me/\S+)')
        if url_pattern.search(message.text or ""):
            await message.delete()
            import asyncio
            warn_msg = await chat.send_message(f"⚠️ {user.mention_html()} لینک ارسال نکن!", parse_mode=ParseMode.HTML)
            await asyncio.sleep(5)
            await warn_msg.delete()
            return
    if chat_id in antiflood_groups:
        import asyncio
        now = datetime.now().timestamp()
        if chat_id not in flood_count: flood_count[chat_id] = {}
        if user.id not in flood_count[chat_id]: flood_count[chat_id][user.id] = []
        flood_count[chat_id][user.id] = [t for t in flood_count[chat_id][user.id] if now - t < 10]
        flood_count[chat_id][user.id].append(now)
        if len(flood_count[chat_id][user.id]) > 5:
            await chat.restrict_member(user.id, ChatPermissions(can_send_messages=False), until_date=datetime.now() + timedelta(minutes=5))
            await chat.send_message(f"🌊 {user.mention_html()} فلاد کرد و 5 دقیقه سکوت شد.", parse_mode=ParseMode.HTML)
            flood_count[chat_id][user.id] = []

async def button_callback(update, context):
    query = update.callback_query
    await query.answer()
    if query.data == "rules":
        await query.message.reply_text("📋 *قوانین گروه:*\n\n1️⃣ احترام به همه\n2️⃣ محتوای نامناسب ممنوع\n3️⃣ اسپم ممنوع\n4️⃣ رعایت ادب", parse_mode=ParseMode.MARKDOWN)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(CommandHandler("unban", unban))
    app.add_handler(CommandHandler("kick", kick))
    app.add_handler(CommandHandler("mute", mute))
    app.add_handler(CommandHandler("unmute", unmute))
    app.add_handler(CommandHandler("warn", warn))
    app.add_handler(CommandHandler("warns", warns_cmd))
    app.add_handler(CommandHandler("resetwarns", resetwarns))
    app.add_handler(CommandHandler("title", set_title))
    app.add_handler(CommandHandler("date", date_cmd))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("id", id_cmd))
    app.add_handler(CommandHandler("info", info))
    app.add_handler(CommandHandler("pin", pin))
    app.add_handler(CommandHandler("unpin", unpin))
    app.add_handler(CommandHandler("lock", lock))
    app.add_handler(CommandHandler("unlock", unlock))
    app.add_handler(CommandHandler("purge", purge))
    app.add_handler(CommandHandler("antilink", antilink_cmd))
    app.add_handler(CommandHandler("antiflood", antiflood_cmd))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, farewell))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, filter_messages))
    app.add_handler(CallbackQueryHandler(button_callback))
    print("🤖 ربات در حال اجراست...")
    app.run_polling()

if __name__ == "__main__":
    main()
