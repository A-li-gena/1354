from aiogram import types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database import Database
from typing import Dict, Any, List

class ModerationSystem:
    def __init__(self, db: Database):
        self.db = db

    def get_moderation_keyboard(self, task_id: int) -> InlineKeyboardMarkup:
        """Клавиатура для модерации задания"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить", callback_data=f"moderate_approve_{task_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"moderate_reject_{task_id}")
            ],
            [
                InlineKeyboardButton(text="✏️ Изменить цену", callback_data=f"moderate_price_{task_id}"),
                InlineKeyboardButton(text="📝 Изменить описание", callback_data=f"moderate_desc_{task_id}")
            ],
            [
                InlineKeyboardButton(text="🔧 Изменить требования", callback_data=f"moderate_req_{task_id}"),
                InlineKeyboardButton(text="📍 Изменить локацию", callback_data=f"moderate_loc_{task_id}")
            ],
            [
                InlineKeyboardButton(text="💬 Добавить заметку", callback_data=f"moderate_note_{task_id}"),
                InlineKeyboardButton(text="⏭️ Следующее", callback_data="moderate_next")
            ]
        ])

    def get_task_approval_keyboard(self, task_id: int) -> InlineKeyboardMarkup:
        """Клавиатура для заказчика - одобрение изменений"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Согласен", callback_data=f"customer_approve_{task_id}"),
                InlineKeyboardButton(text="❌ Не согласен", callback_data=f"customer_reject_{task_id}")
            ],
            [
                InlineKeyboardButton(text="💬 Связаться с админом", callback_data=f"contact_admin_{task_id}")
            ]
        ])

    async def format_task_for_moderation(self, task: Dict[str, Any]) -> str:
        """Форматирование задания для модерации"""
        required_roles = task.get('required_roles', [])
        required_counts = task.get('required_counts', {})
        
        roles_text = ""
        if required_roles:
            roles_list = []
            for role in required_roles:
                count = required_counts.get(role, 1)
                roles_list.append(f"{role}: {count} чел.")
            roles_text = f"\n👥 <b>Требуются:</b> {', '.join(roles_list)}"

        text = f"""
🆔 <b>Задание #{task['id']}</b>
👤 <b>Заказчик:</b> {task.get('customer_name', 'Неизвестен')}
📝 <b>Название:</b> {task['title']}
📄 <b>Описание:</b> {task.get('description', 'Не указано')}
💰 <b>Цена заказчика:</b> {task.get('price_customer', 0)}₽
📍 <b>Локация:</b> {task.get('location', 'Не указана')}
🚇 <b>Метро:</b> {task.get('metro_station', 'Не указано')}
⏰ <b>Часы:</b> {task.get('hours', 8)}ч
🔐 <b>Только проверенные:</b> {'Да' if task.get('only_verified') else 'Нет'}{roles_text}

📝 <b>Заметки админу:</b> {task.get('admin_notes', 'Нет')}
📅 <b>Создано:</b> {task.get('created_date', 'Неизвестно')}
        """
        return text.strip()

    async def format_task_for_customer(self, task: Dict[str, Any], moderation_notes: str = None) -> str:
        """Форматирование задания для заказчика после модерации"""
        text = f"""
✅ <b>Ваше задание прошло модерацию!</b>

🆔 <b>Задание #{task['id']}</b>
📝 <b>Название:</b> {task['title']}
💰 <b>Стоимость:</b> {task.get('price_customer', 0)}₽
📍 <b>Локация:</b> {task.get('location', 'Не указана')}
⏰ <b>Время:</b> {task.get('hours', 8)} часов

        """
        
        if moderation_notes:
            text += f"\n📋 <b>Комментарии модератора:</b>\n{moderation_notes}\n"
        
        text += "\n<b>Согласны с данными условиями?</b>"
        return text.strip()

    async def send_moderation_notification(self, bot, task: Dict[str, Any]):
        """Отправить уведомление о новом задании на модерацию всем админам"""
        # Получаем всех админов
        async with self.db.db_path as db_path:
            import aiosqlite
            async with aiosqlite.connect(db_path) as db:
                cursor = await db.execute(
                    "SELECT user_id FROM users WHERE user_type IN ('admin', 'moderator')"
                )
                admins = await cursor.fetchall()

        text = f"""
🆕 <b>НОВОЕ ЗАДАНИЕ НА МОДЕРАЦИЮ</b>

{await self.format_task_for_moderation(task)}
                """

        for admin_row in admins:
            admin_id = admin_row[0]
            try:
                await bot.send_message(
                    admin_id, 
                    text, 
                    reply_markup=self.get_moderation_keyboard(task['id']),
                    parse_mode="HTML"
                )
            except Exception as e:
                print(f"Не удалось отправить уведомление админу {admin_id}: {e}")

    async def send_customer_approval(self, bot, customer_id: int, task: Dict[str, Any], moderation_notes: str = None):
        """Отправить заказчику запрос на одобрение изменений"""
        text = await self.format_task_for_customer(task, moderation_notes)
        
        try:
            await bot.send_message(
                customer_id,
                text,
                reply_markup=self.get_task_approval_keyboard(task['id']),
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Не удалось отправить уведомление заказчику {customer_id}: {e}")

class TaskCreationStates:
    """Состояния для создания задания"""
    from aiogram.fsm.state import State, StatesGroup
    
    class CreateTask(StatesGroup):
        waiting_for_title = State()
        waiting_for_description = State()
        waiting_for_price = State()
        waiting_for_location = State()
        waiting_for_metro = State()
        waiting_for_hours = State()
        waiting_for_roles = State()
        waiting_for_role_counts = State()
        waiting_for_start_date = State()
        waiting_for_admin_notes = State()
        confirming = State()

class ModerationStates:
    """Состояния для модерации"""
    from aiogram.fsm.state import State, StatesGroup
    
    class ModerateTask(StatesGroup):
        waiting_for_worker_price = State()
        waiting_for_description_edit = State()
        waiting_for_location_edit = State()
        waiting_for_notes = State()
        waiting_for_requirements_edit = State()

def get_metro_stations_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора станций метро"""
    stations = [
        "Автово", "Адмиралтейская", "Академическая", "Балтийская", "Василеостровская",
        "Владимирская", "Волковская", "Выборгская", "Гостиный двор", "Гражданский проспект",
        "Горный институт", "Девяткино", "Достоевская", "Елизаровская", "Звёздная",
        "Кировский завод", "Комендантский проспект", "Крестовский остров", "Ладожская",
        "Ленинский проспект", "Лесная", "Лиговский проспект", "Маяковская", "Московская",
        "Московские ворота", "Нарвская", "Невский проспект", "Новочеркасская", "Обводный канал",
        "Парк Победы", "Петроградская", "Пионерская", "Площадь Александра Невского",
        "Площадь Восстания", "Площадь Ленина", "Площадь Мужества", "Политехническая",
        "Приморская", "Проспект Ветеранов", "Пушкинская", "Рыбацкое", "Садовая",
        "Сенная площадь", "Спасская", "Старая Деревня", "Технологический институт",
        "Удельная", "Фрунзенская", "Чёрная речка", "Чернышевская", "Чкаловская", "Электросила"
    ]
    
    keyboard = []
    for i in range(0, len(stations), 2):
        row = []
        row.append(InlineKeyboardButton(text=stations[i], callback_data=f"metro_{stations[i]}"))
        if i + 1 < len(stations):
            row.append(InlineKeyboardButton(text=stations[i + 1], callback_data=f"metro_{stations[i + 1]}"))
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_metro")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_roles_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора ролей"""
    roles = [
        ("📦 Грузчик", "gruzchik"),
        ("🚛 Водитель", "voditel"),
        ("🏗️ Такелажник", "takelazhnik"),
        ("🔧 Сборщик мебели", "sborschik"),
        ("🧽 Уборщик", "uborschik"),
        ("⚡ Электрик", "elektrik")
    ]
    
    keyboard = []
    for i in range(0, len(roles), 2):
        row = []
        row.append(InlineKeyboardButton(text=roles[i][0], callback_data=f"role_{roles[i][1]}"))
        if i + 1 < len(roles):
            row.append(InlineKeyboardButton(text=roles[i + 1][0], callback_data=f"role_{roles[i + 1][1]}"))
        keyboard.append(row)
    
    keyboard.append([
        InlineKeyboardButton(text="✅ Подтвердить выбор", callback_data="confirm_roles"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_roles")
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def get_hours_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора количества часов"""
    keyboard = []
    # Создаем кнопки от 4 до 24 часов
    for hour in range(4, 25, 4):
        row = []
        for h in range(hour, min(hour + 4, 25)):
            row.append(InlineKeyboardButton(text=f"{h}ч", callback_data=f"hours_{h}"))
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_hours")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)