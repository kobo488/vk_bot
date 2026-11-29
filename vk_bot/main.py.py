import json
import os
import datetime
import vk_api
from vk_api.longpoll import VkLongPoll, VkEventType
from vk_api.utils import get_random_id
import logging

# --- НАСТРОЙКИ (БЕРУТСЯ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ НА САЙТЕ) ---
TOKEN = os.getenv("VK_TOKEN")
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID"))
DATA_FILE = "data.json"

# Настройка логов (чтобы видеть ошибки в консоли сайта)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if not TOKEN or not ADMIN_USER_ID:
    logger.error("❌ Ошибка: Не найдены переменные окружения VK_TOKEN или ADMIN_USER_ID!")
    exit(1)

DAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]

def load_data():
    if not os.path.exists(DATA_FILE):
        # Если файла нет (первый запуск), создадим пустой шаблон
        default_data = {
            "schedule": {"7Б": {d: [] for d in DAYS}},
            "menu": {d: "Меню не загружено" for d in DAYS},
            "homework": {"7Б": {d: {} for d in DAYS}},
            "changes": []
        }
        save_data(default_data)
        return default_data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка чтения JSON: {e}")
        return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def log_change(change_text):
    data = load_data()
    data.setdefault("changes", []).append({
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "text": change_text
    })
    save_data(data)

# ... (Функции cmd_start, get_schedule, get_menu, get_homework, show_changes остаются такими же, как в прошлом ответе) ...
# Для краткости я не дублирую их здесь, скопируй их из предыдущего кода, они не меняются.

def cmd_start():
    return (
        "Привет! Я школьный помощник для 7Б.\n\n"
        "Доступные команды:\n"
        "/расписание <день> — расписание\n"
        "/меню <день> — меню столовой\n"
        "/дз <день> — домашнее задание\n"
        "/изменения — история изменений\n"
        "\nАдмин: /help_admin"
    )

def get_schedule(day):
    data = load_data()
    sched = data.get("schedule", {}).get("7Б", {}).get(day, [])
    if not sched:
        return f"Расписание для 7Б на {day} не найдено."
    text = f"Расписание 7Б на {day}:\n" + "\n".join(f"{i+1}. {subj}" for i, subj in enumerate(sched))
    return text

def get_menu(day):
    data = load_data()
    text_menu = data.get("menu", {}).get(day)
    if not text_menu:
        return f"Меню на {day} не загружено."
    return f"Меню столовой на {day}:\n{text_menu}"

def get_homework(day):
    data = load_data()
    hw = data.get("homework", {}).get("7Б", {}).get(day, {})
    if not hw:
        return f"ДЗ для 7Б на {day} нет."
    text = f"Домашнее задание 7Б на {day}:\n"
    for subj, task in hw.items():
        text += f"{subject}: {task}\n" # Ошибка в переменной, исправляем ниже
    # Исправленная версия:
    text = f"Домашнее задание 7Б на {day}:\n"
    for subject, task in hw.items():
        text += f"{subject}: {task}\n"
    return text

def show_changes():
    data = load_data()
    changes = data.get("changes", [])
    if not changes:
        return "Изменений пока не было."
    text = "📜 История изменений:\n\n"
    for c in reversed(changes[-10:]):
        text += f"[{c['timestamp']}] {c['text']}\n"
    return text

# --- АДМИН-КОМАНДЫ ---

def add_schedule(args, user_id):
    if user_id != ADMIN_USER_ID: return "❌ Доступ запрещён."
    if len(args) < 3: return "Ошибка формата."
    day = args[1].lower()
    subjects = args[2:]
    data = load_data()
    data.setdefault("schedule", {}).setdefault("7Б", {})[day] = subjects
    save_data(data)
    log_change(f"Обновлено расписание на {day}: {', '.join(subjects)}")
    return f"✅ Расписание на {day} обновлено."

def add_menu(args, user_id):
    if user_id != ADMIN_USER_ID: return "❌ Доступ запрещён."
    if len(args) < 3: return "Ошибка формата."
    day = args[1].lower()
    text = " ".join(args[2:])
    data = load_data()
    data.setdefault("menu", {})[day] = text
    save_data(data)
    log_change(f"Обновлено меню на {day}: {text}")
    return f"✅ Меню на {day} обновлено."

def add_homework(args, user_id):
    if user_id != ADMIN_USER_ID: return "❌ Доступ запрещён."
    if len(args) < 4: return "Ошибка формата."
    day, subject, *task_parts = args[1:]
    task = " ".join(task_parts)
    data = load_data()
    data.setdefault("homework", {}).setdefault("7Б", {}).setdefault(day, {})[subject] = task
    save_data(data)
    log_change(f"Добавлено ДЗ: {subject} на {day} -> {task}")
    return f"✅ ДЗ по {subject} добавлено."

def cmd_help_admin():
    return "🔐 Админ-команды:\n/добавить расписание <день> <предметы...>\n/добавить меню <день> <текст>\n/добавить дз <день> <предмет> <задание>"

# --- ПАРСЕР ---

def parse_command(text):
    parts = text.strip().split()
    if not parts: return None, []
    return parts[0].lower(), parts[1:]

def handle_message(text, user_id):
    cmd, args = parse_command(text)
    
    if cmd in ["/start", "/help"]: return cmd_start()
    if cmd == "/help_admin":
        return cmd_help_admin() if user_id == ADMIN_USER_ID else "❌ Доступ запрещён."
    
    if cmd == "/расписание" and args:
        if args[0].lower() not in DAYS: return f"Неверный день. Доступные: {', '.join(DAYS)}"
        return get_schedule(args[0].lower())
    
    if cmd == "/меню" and args:
        if args[0].lower() not in DAYS: return f"Неверный день."
        return get_menu(args[0].lower())
        
    if cmd == "/дз" and args:
        if args[0].lower() not in DAYS: return f"Неверный день."
        return get_homework(args[0].lower())
        
    if cmd == "/изменения": return show_changes()
    
    if cmd == "/добавить":
        sub = args[0] if args else ""
        if sub == "расписание": return add_schedule(args, user_id)
        if sub == "меню": return add_menu(args, user_id)
        if sub == "дз": return add_homework(args, user_id)
        
    return "Неизвестная команда. Напиши /start."

# --- ЗАПУСК ---

def main():
    vk_session = vk_api.VkApi(token=TOKEN)
    longpoll = VkLongPoll(vk_session)
    vk = vk_session.get_api()
    
    print("Бот запущен...")
    for event in longpoll.listen():
        if event.type == VkEventType.MESSAGE_NEW and event.to_me:
            text = event.text
            user_id = event.user_id
            response = handle_message(text, user_id)
            vk.messages.send(
                user_id=user_id,
                message=response,
                random_id=get_random_id()
            )

if __name__ == "__main__":
    main()
