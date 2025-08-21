from aiogram import types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import State, StatesGroup
from database import Database
from typing import Dict, Any, List, Optional

class ChatStates(StatesGroup):
    """Состояния для чат-системы"""
    waiting_for_message = State()
    waiting_for_dispute_description = State()

class ChatSystem:
    def __init__(self, db: Database):
        self.db = db

    def get_chat_types_keyboard(self, task_id: int) -> InlineKeyboardMarkup:
        """Клавиатура выбора типов чатов"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💬 Общий чат задания", callback_data=f"chat_task_{task_id}"),
                InlineKeyboardButton(text="🆘 Поддержка", callback_data=f"chat_support_{task_id}")
            ],
            [
                InlineKeyboardButton(text="⚖️ Споры", callback_data=f"chat_dispute_{task_id}"),
                InlineKeyboardButton(text="📝 Заметки", callback_data=f"task_notes_{task_id}")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_task")
            ]
        ])

    def get_support_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура поддержки"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="❓ Вопрос по заданию", callback_data="support_task_question"),
                InlineKeyboardButton(text="💰 Вопрос по оплате", callback_data="support_payment_question")
            ],
            [
                InlineKeyboardButton(text="🐛 Сообщить об ошибке", callback_data="support_bug_report"),
                InlineKeyboardButton(text="💡 Предложение", callback_data="support_suggestion")
            ],
            [
                InlineKeyboardButton(text="📞 Связаться с админом", callback_data="support_contact_admin"),
                InlineKeyboardButton(text="📋 FAQ", callback_data="support_faq")
            ],
            [
                InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
            ]
        ])

    def get_dispute_types_keyboard(self, task_id: int) -> InlineKeyboardMarkup:
        """Клавиатура типов споров"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💰 Вопрос по оплате", callback_data=f"dispute_payment_{task_id}"),
                InlineKeyboardButton(text="⏰ Нарушение сроков", callback_data=f"dispute_time_{task_id}")
            ],
            [
                InlineKeyboardButton(text="👤 Неявка исполнителя", callback_data=f"dispute_absence_{task_id}"),
                InlineKeyboardButton(text="❌ Некачественная работа", callback_data=f"dispute_quality_{task_id}")
            ],
            [
                InlineKeyboardButton(text="📝 Другое", callback_data=f"dispute_other_{task_id}"),
                InlineKeyboardButton(text="🔙 Назад", callback_data=f"task_chats_{task_id}")
            ]
        ])

    def get_task_interface_keyboard(self, task_id: int, user_type: str) -> InlineKeyboardMarkup:
        """Интерфейс задания в зависимости от типа пользователя"""
        keyboard = []
        
        if user_type == 'customer':
            # Интерфейс заказчика
            keyboard = [
                [
                    InlineKeyboardButton(text="👥 Нанятые", callback_data=f"task_hired_{task_id}"),
                    InlineKeyboardButton(text="📋 Отклики", callback_data=f"task_responses_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="📄 Документы", callback_data=f"task_docs_{task_id}"),
                    InlineKeyboardButton(text="💬 Чаты", callback_data=f"task_chats_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="✅ Подтвердить выполнение", callback_data=f"task_confirm_{task_id}"),
                    InlineKeyboardButton(text="⭐ Оценить исполнителей", callback_data=f"task_rate_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="📝 Заметки", callback_data=f"task_notes_{task_id}"),
                    InlineKeyboardButton(text="👁️ Кто на месте", callback_data=f"task_presence_{task_id}")
                ]
            ]
        elif user_type == 'worker':
            # Интерфейс исполнителя
            keyboard = [
                [
                    InlineKeyboardButton(text="💬 Чат с заказчиком", callback_data=f"chat_task_{task_id}"),
                    InlineKeyboardButton(text="🆘 Поддержка", callback_data=f"chat_support_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="⚖️ Споры", callback_data=f"chat_dispute_{task_id}"),
                    InlineKeyboardButton(text="📝 Заметки", callback_data=f"task_notes_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="✅ На месте", callback_data=f"worker_arrived_{task_id}"),
                    InlineKeyboardButton(text="❌ Не выйду", callback_data=f"worker_cancel_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="🏁 Выполнил задание", callback_data=f"worker_completed_{task_id}"),
                    InlineKeyboardButton(text="⭐ Оценить заказчика", callback_data=f"rate_customer_{task_id}")
                ]
            ]
        elif user_type in ['admin', 'moderator']:
            # Интерфейс админа/модератора  
            keyboard = [
                [
                    InlineKeyboardButton(text="👥 Участники", callback_data=f"admin_participants_{task_id}"),
                    InlineKeyboardButton(text="💬 Все чаты", callback_data=f"admin_chats_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="📄 Документы", callback_data=f"task_docs_{task_id}"),
                    InlineKeyboardButton(text="📊 Отчеты", callback_data=f"admin_reports_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="📝 Заметки", callback_data=f"task_notes_{task_id}"),
                    InlineKeyboardButton(text="👁️ Контроль присутствия", callback_data=f"admin_presence_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="⚖️ Споры", callback_data=f"admin_disputes_{task_id}"),
                    InlineKeyboardButton(text="📞 Экстренная связь", callback_data=f"admin_emergency_{task_id}")
                ]
            ]
        
        keyboard.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)

    async def create_task_chat(self, task_id: int) -> int:
        """Создать общий чат для задания"""
        # Получаем участников задания
        participants = await self.get_task_participants(task_id)
        
        chat_id = await self.db.create_chat(
            task_id=task_id,
            chat_type="task_general",
            participants=participants,
            title=f"Общий чат задания #{task_id}"
        )
        return chat_id

    async def create_support_chat(self, user_id: int, task_id: int = None) -> int:
        """Создать чат поддержки"""
        # Получаем админов и модераторов
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            cursor = await db.execute(
                "SELECT user_id FROM users WHERE user_type IN ('admin', 'moderator')"
            )
            staff = await cursor.fetchall()
        
        participants = [user_id] + [staff_row[0] for staff_row in staff]
        
        chat_id = await self.db.create_chat(
            task_id=task_id,
            chat_type="support",
            participants=participants,
            title=f"Поддержка - Пользователь {user_id}"
        )
        return chat_id

    async def get_task_participants(self, task_id: int) -> List[int]:
        """Получить участников задания"""
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            # Получаем заказчика
            cursor = await db.execute(
                "SELECT customer_id FROM tasks WHERE id = ?",
                (task_id,)
            )
            result = await cursor.fetchone()
            customer_id = result[0] if result else None
            
            # Получаем исполнителей (кто откликнулся и был принят)
            cursor = await db.execute(
                "SELECT user_id FROM responses WHERE task_id = ? AND status = 'accepted'",
                (task_id,)
            )
            workers = await cursor.fetchall()
            
            participants = []
            if customer_id:
                participants.append(customer_id)
            participants.extend([worker[0] for worker in workers])
            
            return participants

    async def format_chat_message(self, message: Dict[str, Any], sender_name: str) -> str:
        """Форматировать сообщение чата"""
        timestamp = message.get('created_date', '')
        if timestamp:
            from datetime import datetime
            try:
                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                timestamp = dt.strftime('%d.%m.%Y %H:%M')
            except:
                timestamp = timestamp[:16]  # Fallback
        
        return f"<b>{sender_name}</b> ({timestamp}):\n{message['message']}"

    async def send_chat_notification(self, bot, chat_id: int, sender_id: int, message: str):
        """Отправить уведомление участникам чата о новом сообщении"""
        # Получаем участников чата
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            cursor = await db.execute(
                "SELECT participants FROM chats WHERE id = ?",
                (chat_id,)
            )
            result = await cursor.fetchone()
            if not result:
                return
            
            import json
            participants = json.loads(result[0])
            
            # Получаем имя отправителя
            cursor = await db.execute(
                "SELECT first_name FROM users WHERE user_id = ?",
                (sender_id,)
            )
            sender_result = await cursor.fetchone()
            sender_name = sender_result[0] if sender_result else f"Пользователь {sender_id}"
        
        # Отправляем уведомления всем участникам кроме отправителя
        for participant in participants:
            if participant != sender_id:
                try:
                    await bot.send_message(
                        participant,
                        f"💬 <b>Новое сообщение в чате</b>\n\n"
                        f"От: {sender_name}\n"
                        f"Сообщение: {message[:100]}...",
                        parse_mode="HTML"
                    )
                except Exception as e:
                    print(f"Не удалось отправить уведомление пользователю {participant}: {e}")

    def get_faq_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура FAQ"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="❓ Как найти задание?", callback_data="faq_find_task"),
                InlineKeyboardButton(text="💰 Как получить оплату?", callback_data="faq_payment")
            ],
            [
                InlineKeyboardButton(text="⭐ Как работает рейтинг?", callback_data="faq_rating"),
                InlineKeyboardButton(text="🏖️ Как оформить отпуск?", callback_data="faq_vacation")
            ],
            [
                InlineKeyboardButton(text="👑 Статус 'Проверенный'", callback_data="faq_verified"),
                InlineKeyboardButton(text="🎯 Статус 'Приоритетный'", callback_data="faq_priority")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад к поддержке", callback_data="back_to_support")
            ]
        ])

    async def get_faq_answer(self, faq_type: str) -> str:
        """Получить ответ FAQ"""
        answers = {
            "find_task": """
❓ <b>Как найти подходящее задание?</b>

1. Используйте кнопку <b>"🔍 Поиск заданий"</b>
2. Просматривайте доступные задания
3. Обращайте внимание на:
   • 📍 Локацию и метро
   • 💰 Оплату
   • ⏰ Время работы
   • 👥 Требуемые роли

<b>Советы:</b>
• Установите нужные роли в профиле
• Включите уведомления о новых заданиях
• Откликайтесь быстро на подходящие задания
            """,
            
            "payment": """
💰 <b>Как работает система оплаты?</b>

<b>Стандартные выплаты:</b>
• Каждую пятницу автоматически
• На указанные вами реквизиты

<b>Досрочный вывод:</b>
• Доступен в любое время
• Комиссия 25% от суммы вывода
• Предупреждение перед операцией

<b>Бонусы:</b>
• За каждые 5 заданий: +1000₽
• За статус "Приоритетный": +15% к ставке
• Реферальная программа: 5% от заработка друга
            """,
            
            "rating": """
⭐ <b>Как работает система рейтинга?</b>

<b>На рейтинг влияет:</b>
• ✅ Выполненные задания (+)
• ⭐ Оценки от заказчиков (+)
• ❌ Пропуски заданий (-)
• 🚫 Неявки без предупреждения (--)

<b>Последствия низкого рейтинга:</b>
• Меньше видимых заданий
• Заказчики реже выбирают
• Возможна блокировка при критично низком

<b>Восстановление:</b>
• Качественно выполняйте задания
• Всегда предупреждайте о невозможности выйти
            """,
            
            "vacation": """
🏖️ <b>Как оформить отпуск?</b>

1. Зайдите в <b>"👤 Мой профиль"</b>
2. Выберите <b>"🏖️ Отпуск"</b>
3. Укажите даты начала и окончания
4. Подтвердите

<b>Во время отпуска:</b>
• Задания не будут показываться
• Уведомления отключены
• Автоматическое возвращение после окончания

<b>Важно:</b>
• Оформляйте заранее
• Нельзя уйти в отпуск с активными заданиями
            """,
            
            "verified": """
👑 <b>Статус "Проверенный"</b>

<b>Как получить:</b>
• Выполнить минимум 10 заданий
• Средний рейтинг выше 4.5
• Отсутствие серьезных нарушений

<b>Преимущества:</b>
• Доступ к эксклюзивным заданиям
• Приоритет у заказчиков
• Более высокие ставки
• Специальная отметка в профиле

<b>Поддержание статуса:</b>
• Не нарушайте дисциплину
• Поддерживайте высокий рейтинг
            """,
            
            "priority": """
🎯 <b>Статус "Приоритетный"</b>

<b>Как получить:</b>
• Выполнить минимум 10 заданий
• Высокие оценки от заказчиков
• Стабильная работа без пропусков

<b>Преимущества:</b>
• +15% к базовой ставке
• Выделение в поиске заказчиков
• Приоритетные уведомления
• Доступ к премиум заданиям

<b>Важно:</b>
• Статус пересматривается ежемесячно
• При снижении качества может быть отозван
            """
        }
        
        return answers.get(faq_type, "Информация не найдена")

    def get_presence_control_keyboard(self, task_id: int, participants: List[Dict]) -> InlineKeyboardMarkup:
        """Клавиатура контроля присутствия"""
        keyboard = []
        
        for participant in participants:
            user_id = participant['user_id']
            name = participant.get('name', f'ID {user_id}')
            status = participant.get('is_present', None)
            
            if status is True:
                button_text = f"✅ {name}"
                callback_data = f"presence_absent_{task_id}_{user_id}"
            elif status is False:
                button_text = f"❌ {name}"  
                callback_data = f"presence_present_{task_id}_{user_id}"
            else:
                button_text = f"❓ {name}"
                callback_data = f"presence_present_{task_id}_{user_id}"
            
            keyboard.append([InlineKeyboardButton(text=button_text, callback_data=callback_data)])
        
        keyboard.append([
            InlineKeyboardButton(text="✅ Все на месте", callback_data=f"presence_all_present_{task_id}"),
            InlineKeyboardButton(text="📊 Сводка", callback_data=f"presence_summary_{task_id}")
        ])
        keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data=f"task_interface_{task_id}")])
        
        return InlineKeyboardMarkup(inline_keyboard=keyboard)