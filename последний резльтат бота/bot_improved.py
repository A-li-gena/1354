import asyncio
import logging
import os
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

# Импорты наших модулей
from database import Database
from moderation import ModerationSystem, TaskCreationStates, ModerationStates, get_metro_stations_keyboard, get_roles_keyboard, get_hours_keyboard
from chat_system import ChatSystem, ChatStates

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=os.getenv('BOT_TOKEN'))
dp = Dispatcher(storage=MemoryStorage())

# Инициализация систем
db = Database()
moderation = ModerationSystem(db)
chat_system = ChatSystem(db)

# ============= СОСТОЯНИЯ FSM =============
class ReminderStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_date = State()

class NotificationStates(StatesGroup):
    setting_up = State()

class VacationStates(StatesGroup):
    waiting_for_start_date = State()
    waiting_for_end_date = State()

# ============= КЛАВИАТУРЫ =============
def get_main_keyboard(user_type='worker'):
    """Главная клавиатура"""
    base_buttons = [
        [
            KeyboardButton(text="🔍 Поиск заданий"),
            KeyboardButton(text="👤 Мой профиль")
        ],
        [
            KeyboardButton(text="📋 Мои заказы"),
            KeyboardButton(text="🔔 Уведомления")
        ],
        [
            KeyboardButton(text="📅 Напоминания"),
            KeyboardButton(text="⚙️ Настройки")
        ],
        [
            KeyboardButton(text="💬 Поддержка")
        ]
    ]
    
    if user_type == 'admin':
        base_buttons.insert(-1, [KeyboardButton(text="👑 Панель админа")])
    elif user_type == 'customer':
        base_buttons.insert(1, [KeyboardButton(text="📝 Создать задание")])
    
    return ReplyKeyboardMarkup(
        keyboard=base_buttons,
        resize_keyboard=True,
        one_time_keyboard=False
    )

def get_notification_keyboard():
    """Клавиатура уведомлений"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🆕 Новые задания", callback_data="toggle_new_tasks"),
            InlineKeyboardButton(text="⚡ Срочные задания", callback_data="toggle_urgent_tasks")
        ],
        [
            InlineKeyboardButton(text="💰 Высокооплачиваемые", callback_data="toggle_high_pay"),
            InlineKeyboardButton(text="📞 Отклики заказчиков", callback_data="toggle_responses")
        ],
        [
            InlineKeyboardButton(text="📅 Напоминания", callback_data="toggle_reminders"),
            InlineKeyboardButton(text="💬 Сообщения в чатах", callback_data="toggle_chat_messages")
        ],
        [
            InlineKeyboardButton(text="🏖️ Окончание отпуска", callback_data="toggle_vacation_end"),
            InlineKeyboardButton(text="🎯 Персональные", callback_data="toggle_personal")
        ],
        [
            InlineKeyboardButton(text="✅ Включить все", callback_data="enable_all_notifications"),
            InlineKeyboardButton(text="❌ Отключить все", callback_data="disable_all_notifications")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

def get_admin_panel_keyboard():
    """Клавиатура панели админа"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📝 Модерация заданий", callback_data="admin_moderation"),
            InlineKeyboardButton(text="👥 Управление пользователями", callback_data="admin_users")
        ],
        [
            InlineKeyboardButton(text="⚖️ Активные споры", callback_data="admin_disputes"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")
        ],
        [
            InlineKeyboardButton(text="📢 Массовая рассылка", callback_data="admin_broadcast"),
            InlineKeyboardButton(text="⚙️ Настройки системы", callback_data="admin_settings")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

def get_profile_keyboard():
    """Клавиатура профиля"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✏️ Редактировать", callback_data="edit_profile"),
            InlineKeyboardButton(text="🎭 Роли", callback_data="edit_roles")
        ],
        [
            InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings"),
            InlineKeyboardButton(text="💰 Баланс", callback_data="view_balance")
        ],
        [
            InlineKeyboardButton(text="📊 Статистика", callback_data="view_stats"),
            InlineKeyboardButton(text="🔗 Реферальная ссылка", callback_data="referral_link")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

# ============= ОСНОВНЫЕ ОБРАБОТЧИКИ =============
@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Команда /start"""
    user_id = message.from_user.id
    
    # Добавляем пользователя в БД если его нет
    await db.add_user(
        user_id=user_id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )
    
    user = await db.get_user(user_id)
    user_type = user.get('user_type', 'worker') if user else 'worker'
    
    welcome_text = f"""
👋 <b>Добро пожаловать в MoveSPB!</b>

Привет, {message.from_user.first_name}! 
Система поиска работы и исполнителей в Санкт-Петербурге.

🔍 <b>Доступные функции:</b>
• Поиск заданий по вашим навыкам
• Создание заданий (для заказчиков)
• Чат-система для общения
• Система рейтингов и отзывов
• Напоминания и уведомления

🎯 <b>Ваш статус:</b> {get_user_status_text(user)}

Используйте меню ниже для навигации или команды:
/help - Помощь
/profile - Профиль
/tasks - Поиск заданий

<b>Выберите действие:</b>
    """
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard(user_type),
        parse_mode="HTML"
    )

def get_user_status_text(user):
    """Получить текст статуса пользователя"""
    if not user:
        return "Новичок"
    
    status_parts = []
    
    if user.get('is_verified'):
        status_parts.append("✅ Проверенный")
    
    if user.get('is_priority'):
        status_parts.append("🎯 Приоритетный")
    
    user_type_map = {
        'worker': '👷 Исполнитель',
        'customer': '👔 Заказчик', 
        'admin': '👑 Администратор',
        'moderator': '🛡️ Модератор'
    }
    
    status_parts.append(user_type_map.get(user.get('user_type', 'worker'), '👤 Пользователь'))
    
    rating = user.get('rating', 5.0)
    stars = '⭐' * int(rating)
    status_parts.append(f"{stars} ({rating:.1f})")
    
    return " | ".join(status_parts)

# ============= ОБРАБОТЧИКИ СООБЩЕНИЙ =============
@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать доступные задания"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user:
        await message.answer("❌ Пользователь не найден. Используйте /start")
        return
    
    user_roles = user.get('roles', [])
    is_verified = user.get('is_verified', False)
    
    tasks = await db.get_active_tasks(user_roles, is_verified)
    
    if not tasks:
        await message.answer(
            "😔 <b>Доступных заданий пока нет</b>\n\n"
            "• Проверьте ваши роли в профиле\n"
            "• Включите уведомления о новых заданиях\n"
            "• Попробуйте позже",
            parse_mode="HTML"
        )
        return
    
    text = f"🔍 <b>Доступные задания ({len(tasks)})</b>\n\n"
    
    for i, task in enumerate(tasks[:5], 1):
        urgency = "⚡ СРОЧНО! " if task.get('is_urgent') else ""
        verified_only = "🔐 " if task.get('only_verified') else ""
        
        text += f"""
{i}. {urgency}{verified_only}<b>{task['title']}</b>
💰 {task.get('price_worker', 0)}₽ | ⏰ {task.get('hours', 8)}ч  
📍 {task.get('location', 'Не указано')} | 🚇 {task.get('metro_station', 'Не указано')}
"""
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📋 Показать все", callback_data="show_all_tasks"),
            InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")
        ],
        [
            InlineKeyboardButton(text="⚙️ Фильтры", callback_data="task_filters"),
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль пользователя"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user:
        await message.answer("❌ Пользователь не найден. Используйте /start")
        return
    
    roles = user.get('roles', [])
    roles_text = ", ".join(roles) if roles else "Не выбраны"
    
    vacation_text = "Нет"
    if user.get('vacation_start') and user.get('vacation_end'):
        vacation_text = f"С {user['vacation_start']} по {user['vacation_end']}"
    
    text = f"""
👤 <b>Ваш профиль</b>

🆔 <b>ID:</b> {user['user_id']}
👋 <b>Имя:</b> {user.get('first_name', 'Не указано')}
📱 <b>Username:</b> @{user.get('username', 'Не указан')}
📞 <b>Телефон:</b> {user.get('phone', 'Не указан')}

🎯 <b>Статус:</b> {get_user_status_text(user)}
🎭 <b>Роли:</b> {roles_text}
⭐ <b>Рейтинг:</b> {user.get('rating', 5.0):.1f}/5.0
✅ <b>Выполнено заданий:</b> {user.get('completed_tasks', 0)}
❌ <b>Пропущено:</b> {user.get('skipped_tasks', 0)}

💰 <b>Баланс:</b> {user.get('balance', 0)}₽
🎁 <b>Бонусы:</b> {user.get('bonus_balance', 0)}₽

🏖️ <b>Отпуск:</b> {vacation_text}
📅 <b>Регистрация:</b> {user.get('registration_date', '').split()[0]}

🔗 <b>Реферальный код:</b> <code>{user.get('referral_code', 'Не создан')}</code>
    """
    
    await message.answer(text, reply_markup=get_profile_keyboard(), parse_mode="HTML")

@dp.message(F.text == "📝 Создать задание")
async def create_task_start(message: Message, state: FSMContext):
    """Начать создание задания"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user.get('user_type') != 'customer':
        await message.answer("❌ Эта функция доступна только заказчикам")
        return
    
    await state.set_state(TaskCreationStates.waiting_for_title)
    await message.answer(
        "📝 <b>Создание нового задания</b>\n\n"
        "Шаг 1/8: Введите название задания\n"
        "Например: 'Переезд 2-х комнатной квартиры'",
        parse_mode="HTML"
    )

@dp.message(F.text == "💬 Поддержка")
async def show_support(message: Message):
    """Показать меню поддержки"""
    text = """
💬 <b>Центр поддержки</b>

Выберите тему вашего обращения:

❓ <b>Вопрос по заданию</b> - проблемы с поиском или выполнением
💰 <b>Вопрос по оплате</b> - выплаты, комиссии, бонусы
🐛 <b>Сообщить об ошибке</b> - технические проблемы
💡 <b>Предложение</b> - идеи по улучшению сервиса
📞 <b>Связаться с админом</b> - срочные вопросы
📋 <b>FAQ</b> - часто задаваемые вопросы

⏱️ <b>Время ответа:</b> 
• Рабочие дни: до 2 часов
• Выходные: до 6 часов
• Срочные вопросы: до 30 минут
    """
    
    await message.answer(text, reply_markup=chat_system.get_support_keyboard(), parse_mode="HTML")

@dp.message(F.text == "👑 Панель админа")
async def show_admin_panel(message: Message):
    """Показать панель администратора"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user.get('user_type') not in ['admin', 'moderator']:
        await message.answer("❌ У вас нет прав доступа к админ-панели")
        return
    
    # Получаем статистику
    import aiosqlite
    async with aiosqlite.connect(db.db_path) as database:
        cursor = await database.execute("SELECT COUNT(*) FROM tasks WHERE is_moderated = 0")
        pending_tasks = (await cursor.fetchone())[0]
        
        cursor = await database.execute("SELECT COUNT(*) FROM disputes WHERE status = 'open'")
        active_disputes = (await cursor.fetchone())[0]
        
        cursor = await database.execute("SELECT COUNT(*) FROM users WHERE user_type = 'worker'")
        total_workers = (await cursor.fetchone())[0]

    text = f"""
👑 <b>Панель администратора</b>

📊 <b>Текущая статистика:</b>
• 📝 Заданий на модерации: {pending_tasks}
• ⚖️ Активных споров: {active_disputes}  
• 👷 Всего исполнителей: {total_workers}

🛠️ <b>Доступные действия:</b>
• Модерация новых заданий
• Управление пользователями
• Рассмотрение споров
• Массовые рассылки
• Настройки системы

Выберите нужное действие:
    """
    
    await message.answer(text, reply_markup=get_admin_panel_keyboard(), parse_mode="HTML")

# ============= ОБРАБОТЧИКИ СОЗДАНИЯ ЗАДАНИЯ =============
@dp.message(TaskCreationStates.waiting_for_title)
async def process_task_title(message: Message, state: FSMContext):
    """Обработка названия задания"""
    await state.update_data(title=message.text)
    await state.set_state(TaskCreationStates.waiting_for_description)
    
    await message.answer(
        "📄 <b>Шаг 2/8: Описание задания</b>\n\n"
        "Подробно опишите что нужно сделать:\n"
        "• Объем работы\n"
        "• Особые требования\n"
        "• Что предоставляется",
        parse_mode="HTML"
    )

@dp.message(TaskCreationStates.waiting_for_description)
async def process_task_description(message: Message, state: FSMContext):
    """Обработка описания задания"""
    await state.update_data(description=message.text)
    await state.set_state(TaskCreationStates.waiting_for_price)
    
    await message.answer(
        "💰 <b>Шаг 3/8: Стоимость</b>\n\n"
        "Укажите сумму в рублях (только число):\n"
        "Например: 5000",
        parse_mode="HTML"
    )

@dp.message(TaskCreationStates.waiting_for_price)
async def process_task_price(message: Message, state: FSMContext):
    """Обработка цены задания"""
    try:
        price = int(message.text)
        await state.update_data(price_customer=price)
        await state.set_state(TaskCreationStates.waiting_for_location)
        
        await message.answer(
            "📍 <b>Шаг 4/8: Адрес</b>\n\n"
            "Укажите точный адрес выполнения работы:\n"
            "Например: 'ул. Невский проспект, д. 1'",
            parse_mode="HTML"
        )
    except ValueError:
        await message.answer("❌ Введите корректную сумму (только число)")

@dp.message(TaskCreationStates.waiting_for_location)
async def process_task_location(message: Message, state: FSMContext):
    """Обработка локации задания"""
    await state.update_data(location=message.text)
    await state.set_state(TaskCreationStates.waiting_for_metro)
    
    await message.answer(
        "🚇 <b>Шаг 5/8: Ближайшее метро</b>\n\n"
        "Выберите ближайшую станцию метро:",
        reply_markup=get_metro_stations_keyboard(),
        parse_mode="HTML"
    )

# ============= ОБРАБОТЧИКИ CALLBACK QUERY =============
@dp.callback_query(F.data.startswith("metro_"))
async def process_metro_selection(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора метро"""
    metro = callback_query.data.split("_", 1)[1]
    await state.update_data(metro_station=metro)
    await state.set_state(TaskCreationStates.waiting_for_hours)
    
    await callback_query.message.edit_text(
        "⏰ <b>Шаг 6/8: Продолжительность</b>\n\n"
        "Выберите количество часов работы:",
        reply_markup=get_hours_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("hours_"))
async def process_hours_selection(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора часов"""
    hours = int(callback_query.data.split("_")[1])
    await state.update_data(hours=hours)
    await state.set_state(TaskCreationStates.waiting_for_roles)
    
    await callback_query.message.edit_text(
        "👥 <b>Шаг 7/8: Требуемые специалисты</b>\n\n"
        "Выберите какие специалисты нужны:\n"
        "(можно выбрать несколько)",
        reply_markup=get_roles_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback_query: CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    await state.clear()
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    user_type = user.get('user_type', 'worker') if user else 'worker'
    
    await callback_query.message.edit_text(
        "🏠 <b>Главное меню</b>\n\nВыберите действие:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Использовать кнопки ниже ⬇️", callback_data="use_buttons")]
        ]),
        parse_mode="HTML"
    )

# ============= ОБРАБОТЧИКИ МОДЕРАЦИИ =============
@dp.callback_query(F.data == "admin_moderation")
async def show_moderation_queue(callback_query: CallbackQuery):
    """Показать очередь модерации"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user.get('user_type') not in ['admin', 'moderator']:
        await callback_query.answer("❌ Нет прав доступа")
        return
    
    tasks = await db.get_tasks_for_moderation()
    
    if not tasks:
        await callback_query.message.edit_text(
            "✅ <b>Очередь модерации пуста</b>\n\n"
            "Все задания обработаны!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔄 Обновить", callback_data="admin_moderation")],
                [InlineKeyboardButton(text="🏠 Админ-панель", callback_data="back_to_admin")]
            ]),
            parse_mode="HTML"
        )
        return
    
    # Показываем первое задание
    task = tasks[0]
    text = await moderation.format_task_for_moderation(task)
    
    await callback_query.message.edit_text(
        f"📝 <b>Модерация заданий ({len(tasks)} в очереди)</b>\n\n{text}",
        reply_markup=moderation.get_moderation_keyboard(task['id']),
        parse_mode="HTML"
    )

# ============= ГЛАВНАЯ ФУНКЦИЯ =============
async def main():
    """Главная функция запуска бота"""
    await db.init_db()
    logger.info("База данных инициализирована")
    
    logger.info("Бот запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())