#!/usr/bin/env python3
"""Telegram-бот для Raspberry Pi: включает ПК по сети через Wake-on-LAN."""

import asyncio
import logging
import os
import re
import socket

from dotenv import load_dotenv
from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()

BOT_TOKEN = os.environ["BOT_TOKEN"]
PC_MAC = os.environ["PC_MAC"]
PC_IP = os.getenv("PC_IP", "")  # для проверки статуса через ping (необязательно)
BROADCAST = os.getenv("BROADCAST", "255.255.255.255")
WOL_PORT = int(os.getenv("WOL_PORT", "9"))
ALLOWED_USERS = {
    int(x) for x in os.getenv("ALLOWED_USERS", "").replace(" ", "").split(",") if x
}

BTN_ON = "🟢 Включить ПК"
BTN_STATUS = "ℹ️ Статус ПК"
KEYBOARD = ReplyKeyboardMarkup(
    [[KeyboardButton(BTN_ON)], [KeyboardButton(BTN_STATUS)]], resize_keyboard=True
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("pc-bot")


def send_magic_packet(mac: str, broadcast: str = BROADCAST, port: int = WOL_PORT) -> None:
    """Отправляет Wake-on-LAN «магический пакет»: 6 байт 0xFF + MAC × 16."""
    mac_clean = re.sub(r"[^0-9A-Fa-f]", "", mac)
    if len(mac_clean) != 12:
        raise ValueError(f"Некорректный MAC-адрес: {mac}")
    packet = b"\xff" * 6 + bytes.fromhex(mac_clean) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, (broadcast, port))


async def is_pc_online(ip: str) -> bool:
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c", "1", "-W", "1", ip,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    return await proc.wait() == 0


def allowed(update: Update) -> bool:
    user = update.effective_user
    if user and user.id in ALLOWED_USERS:
        return True
    log.warning("Отказано в доступе: %s (id=%s)", user and user.username, user and user.id)
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        await update.message.reply_text(
            f"⛔ Нет доступа. Ваш ID: {update.effective_user.id}\n"
            "Добавьте его в ALLOWED_USERS в файле .env."
        )
        return
    await update.message.reply_text("Привет! Выберите действие:", reply_markup=KEYBOARD)


async def wake(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    if PC_IP and await is_pc_online(PC_IP):
        await update.message.reply_text("✅ ПК уже включён.", reply_markup=KEYBOARD)
        return
    try:
        send_magic_packet(PC_MAC)
    except Exception as e:  # noqa: BLE001
        log.exception("Ошибка отправки WoL")
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=KEYBOARD)
        return
    log.info("Магический пакет отправлен на %s", PC_MAC)
    await update.message.reply_text("📡 Сигнал на включение отправлен.")

    if not PC_IP:
        return
    # Ждём до ~2 минут, пока ПК не ответит на ping
    for _ in range(24):
        await asyncio.sleep(5)
        if await is_pc_online(PC_IP):
            await update.message.reply_text("✅ ПК включился и доступен в сети!", reply_markup=KEYBOARD)
            return
    await update.message.reply_text(
        "⚠️ ПК не ответил за 2 минуты. Проверьте настройки Wake-on-LAN.",
        reply_markup=KEYBOARD,
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    if not PC_IP:
        await update.message.reply_text("PC_IP не задан в .env — статус неизвестен.")
        return
    online = await is_pc_online(PC_IP)
    await update.message.reply_text(
        "🟢 ПК включён" if online else "🔴 ПК выключен", reply_markup=KEYBOARD
    )


def main() -> None:
    if not ALLOWED_USERS:
        log.warning("ALLOWED_USERS пуст — бот никому не будет подчиняться!")
    app = Application.builder().token(BOT_TOKEN).concurrent_updates(True).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("wake", wake))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.Text([BTN_ON]), wake))
    app.add_handler(MessageHandler(filters.Text([BTN_STATUS]), status))
    log.info("Бот запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
