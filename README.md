# Telegram-бот для удалённого включения ПК (Raspberry Pi + Wake-on-LAN)

Бот работает на Raspberry Pi. Нажимаете в Telegram **«🟢 Включить ПК»** — Raspberry Pi
отправляет в локальную сеть Wake-on-LAN «магический пакет», и ПК включается.
Кнопка **«ℹ️ Статус ПК»** проверяет через ping, включён ли компьютер.

Raspberry Pi и ПК должны быть в одной локальной сети (ПК подключён **кабелем**).

## 1. Настройка ПК (Wake-on-LAN)

1. **BIOS/UEFI**: включите `Wake on LAN` / `Power On By PCI-E` / `Resume by LAN`.
   Отключите `ErP Ready` / `Deep Sleep`, если есть.
2. **Windows**: Диспетчер устройств → Сетевая карта → Свойства:
   - «Дополнительно»: `Wake on Magic Packet` = Enabled;
   - «Управление электропитанием»: отметьте «Разрешить устройству выводить компьютер из ждущего режима»
     и «Разрешать вывод только с помощью магического пакета».
   - Рекомендуется отключить «Быстрый запуск» (Панель управления → Электропитание → Действия кнопок питания).
3. Узнайте MAC-адрес и IP ПК: `ipconfig /all` (поле «Физический адрес»).
   Желательно закрепить IP за ПК в настройках роутера (DHCP-резервирование).

## 2. Создание бота

1. Напишите [@BotFather](https://t.me/BotFather) → `/newbot` → получите токен.

## 3. Установка на Raspberry Pi

```bash
cd ~ && git clone <URL этого репозитория> bot_remote && cd bot_remote
```

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
```

```bash
cp .env.example .env && nano .env
```

Заполните `BOT_TOKEN`, `PC_MAC`, `PC_IP`, `BROADCAST`. Свой Telegram ID в `ALLOWED_USERS`
можно узнать так: запустите бота (`venv/bin/python bot.py`), напишите ему `/start` —
он ответит «Нет доступа. Ваш ID: …». Впишите ID в `.env` и перезапустите.

## 4. Автозапуск (systemd)

Если пользователь или путь отличаются от `pi` и `/home/pi/bot_remote`, поправьте `pc-bot.service`.

```bash
sudo cp pc-bot.service /etc/systemd/system/
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now pc-bot
```

Логи:

```bash
journalctl -u pc-bot -f
```

## Команды

| Кнопка / команда | Действие |
|---|---|
| 🟢 Включить ПК / `/wake` | Отправить WoL-пакет и дождаться, пока ПК появится в сети |
| ℹ️ Статус ПК / `/status` | Проверить, включён ли ПК |

## Если ПК не включается

- Проверьте вручную с Raspberry Pi: `sudo apt install wakeonlan && wakeonlan -i 192.168.1.255 AA:BB:CC:DD:EE:FF`.
- Попробуйте `BROADCAST=255.255.255.255` или порт `WOL_PORT=7`.
- Убедитесь, что после выключения ПК на сетевой карте горят индикаторы — значит, на неё подаётся питание.
- Wi-Fi-адаптеры ПК обычно не поддерживают WoL из выключенного состояния — нужен кабель.
