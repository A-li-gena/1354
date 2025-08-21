import aiosqlite
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any

class Database:
    def __init__(self, db_path="bot.db"):
        self.db_path = db_path

    async def init_db(self):
        """Инициализация базы данных с улучшенной структурой"""
        async with aiosqlite.connect(self.db_path) as db:
            # Пользователи
            await db.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    phone TEXT,
                    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    notifications TEXT DEFAULT '{}',
                    is_active BOOLEAN DEFAULT 1,
                    user_type TEXT DEFAULT 'worker',
                    is_verified BOOLEAN DEFAULT 0,
                    is_priority BOOLEAN DEFAULT 0,
                    completed_tasks INTEGER DEFAULT 0,
                    skipped_tasks INTEGER DEFAULT 0,
                    rating REAL DEFAULT 5.0,
                    vacation_start DATE,
                    vacation_end DATE,
                    roles TEXT DEFAULT '[]',
                    balance INTEGER DEFAULT 0,
                    bonus_balance INTEGER DEFAULT 0,
                    referral_code TEXT UNIQUE,
                    referred_by INTEGER,
                    login_token TEXT,
                    login_password TEXT,
                    admin_notes TEXT
                )
            ''')

            # Задания с расширенными полями
            await db.execute('''
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    price_customer INTEGER,
                    price_worker INTEGER,
                    location TEXT,
                    metro_station TEXT,
                    category TEXT,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    start_date DATETIME,
                    end_date DATETIME,
                    hours INTEGER DEFAULT 8,
                    is_active BOOLEAN DEFAULT 1,
                    is_moderated BOOLEAN DEFAULT 0,
                    status TEXT DEFAULT 'pending',
                    customer_id INTEGER,
                    admin_notes TEXT,
                    moderation_notes TEXT,
                    required_roles TEXT DEFAULT '[]',
                    required_counts TEXT DEFAULT '{}',
                    only_verified BOOLEAN DEFAULT 0,
                    is_urgent BOOLEAN DEFAULT 0,
                    documents TEXT DEFAULT '[]',
                    FOREIGN KEY (customer_id) REFERENCES users (user_id)
                )
            ''')

            # Отклики с расширенной информацией
            await db.execute('''
                CREATE TABLE IF NOT EXISTS responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    task_id INTEGER,
                    response_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending',
                    worker_notes TEXT,
                    is_present BOOLEAN,
                    arrived_at DATETIME,
                    completed BOOLEAN DEFAULT 0,
                    completed_at DATETIME,
                    rating_from_customer INTEGER,
                    rating_from_worker INTEGER,
                    photo_report TEXT,
                    customer_confirmed BOOLEAN DEFAULT 0,
                    worker_confirmed BOOLEAN DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            ''')

            # Чаты
            await db.execute('''
                CREATE TABLE IF NOT EXISTS chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    chat_type TEXT NOT NULL,
                    participants TEXT NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    title TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            ''')

            # Сообщения чатов
            await db.execute('''
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER,
                    user_id INTEGER,
                    message TEXT,
                    message_type TEXT DEFAULT 'text',
                    file_path TEXT,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_read BOOLEAN DEFAULT 0,
                    FOREIGN KEY (chat_id) REFERENCES chats (id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')

            # Споры
            await db.execute('''
                CREATE TABLE IF NOT EXISTS disputes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    initiated_by INTEGER,
                    dispute_type TEXT,
                    description TEXT,
                    status TEXT DEFAULT 'open',
                    admin_assigned INTEGER,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    resolved_date DATETIME,
                    resolution TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks (id),
                    FOREIGN KEY (initiated_by) REFERENCES users (user_id),
                    FOREIGN KEY (admin_assigned) REFERENCES users (user_id)
                )
            ''')

            # Напоминания (уже существует)
            await db.execute('''
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    title TEXT NOT NULL,
                    description TEXT,
                    reminder_date DATETIME NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_sent BOOLEAN DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')

            # Бонусы и транзакции
            await db.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    transaction_type TEXT,
                    amount INTEGER,
                    description TEXT,
                    task_id INTEGER,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending',
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            ''')

            # Настройки системы
            await db.execute('''
                CREATE TABLE IF NOT EXISTS system_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setting_key TEXT UNIQUE,
                    setting_value TEXT,
                    description TEXT,
                    updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            await db.commit()

        # Добавляем базовые настройки
        await self.init_system_settings()

    async def init_system_settings(self):
        """Инициализация системных настроек"""
        settings = {
            'bonus_per_tasks': '1000',  # Бонус за каждые 5 заданий
            'priority_tasks_threshold': '10',  # Количество заданий для статуса "приоритетный"
            'verified_tasks_threshold': '10',  # Количество заданий для статуса "проверенный"
            'early_withdrawal_fee': '25',  # Комиссия за досрочный вывод в %
            'referral_percentage': '5',  # Процент с реферала
            'min_referral_tasks': '5',  # Минимум заданий реферала для выплаты
            'withdrawal_day': '5',  # День недели выплат (1=понедельник, 5=пятница)
            'max_skips_before_rating_drop': '2'  # Максимум пропусков до снижения рейтинга
        }
        
        async with aiosqlite.connect(self.db_path) as db:
            for key, value in settings.items():
                await db.execute('''
                    INSERT OR IGNORE INTO system_settings (setting_key, setting_value, description)
                    VALUES (?, ?, ?)
                ''', (key, value, f'Системная настройка: {key}'))
            await db.commit()

    async def get_system_setting(self, key: str) -> str:
        """Получить системную настройку"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT setting_value FROM system_settings WHERE setting_key = ?',
                (key,)
            )
            result = await cursor.fetchone()
            return result[0] if result else None

    async def update_system_setting(self, key: str, value: str):
        """Обновить системную настройку"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                UPDATE system_settings 
                SET setting_value = ?, updated_date = CURRENT_TIMESTAMP 
                WHERE setting_key = ?
            ''', (value, key))
            await db.commit()

    # Методы для работы с пользователями
    async def add_user(self, user_id: int, username: str = None, first_name: str = None, user_type: str = 'worker'):
        """Добавить пользователя"""
        import uuid
        referral_code = str(uuid.uuid4())[:8].upper()
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT OR IGNORE INTO users 
                (user_id, username, first_name, user_type, referral_code) 
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, username, first_name, user_type, referral_code))
            await db.commit()

    async def get_user(self, user_id: int) -> Dict[str, Any]:
        """Получить пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT * FROM users WHERE user_id = ?',
                (user_id,)
            )
            row = await cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                user = dict(zip(columns, row))
                # Парсим JSON поля
                user['notifications'] = json.loads(user['notifications'] or '{}')
                user['roles'] = json.loads(user['roles'] or '[]')
                return user
            return None

    async def update_user_field(self, user_id: int, field: str, value: Any):
        """Обновить поле пользователя"""
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f'''
                UPDATE users SET {field} = ? WHERE user_id = ?
            ''', (value, user_id))
            await db.commit()

    # Методы для работы с заданиями
    async def create_task(self, customer_id: int, task_data: Dict[str, Any]) -> int:
        """Создать задание"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                INSERT INTO tasks (
                    customer_id, title, description, price_customer, location,
                    metro_station, category, start_date, end_date, hours,
                    required_roles, required_counts, only_verified, admin_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                customer_id,
                task_data.get('title'),
                task_data.get('description'),
                task_data.get('price_customer'),
                task_data.get('location'),
                task_data.get('metro_station'),
                task_data.get('category'),
                task_data.get('start_date'),
                task_data.get('end_date'),
                task_data.get('hours', 8),
                json.dumps(task_data.get('required_roles', [])),
                json.dumps(task_data.get('required_counts', {})),
                task_data.get('only_verified', False),
                task_data.get('admin_notes', '')
            ))
            task_id = cursor.lastrowid
            await db.commit()
            return task_id

    async def get_tasks_for_moderation(self) -> List[Dict[str, Any]]:
        """Получить задания для модерации"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                SELECT t.*, u.first_name as customer_name, u.username as customer_username
                FROM tasks t
                LEFT JOIN users u ON t.customer_id = u.user_id
                WHERE t.is_moderated = 0 AND t.is_active = 1
                ORDER BY t.created_date ASC
            ''')
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            tasks = []
            for row in rows:
                task = dict(zip(columns, row))
                task['required_roles'] = json.loads(task['required_roles'] or '[]')
                task['required_counts'] = json.loads(task['required_counts'] or '{}')
                task['documents'] = json.loads(task['documents'] or '[]')
                tasks.append(task)
            return tasks

    async def moderate_task(self, task_id: int, price_worker: int, moderation_notes: str = None):
        """Модерировать задание"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                UPDATE tasks 
                SET is_moderated = 1, price_worker = ?, moderation_notes = ?, status = 'moderated'
                WHERE id = ?
            ''', (price_worker, moderation_notes, task_id))
            await db.commit()

    async def get_active_tasks(self, user_roles: List[str] = None, only_verified: bool = False) -> List[Dict[str, Any]]:
        """Получить активные задания для пользователя"""
        query = '''
            SELECT t.*, u.first_name as customer_name 
            FROM tasks t
            LEFT JOIN users u ON t.customer_id = u.user_id
            WHERE t.is_active = 1 AND t.is_moderated = 1 AND t.status = 'moderated'
        '''
        params = []
        
        if only_verified:
            query += ' AND t.only_verified = 1'
        
        query += ' ORDER BY t.is_urgent DESC, t.created_date DESC'
        
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            tasks = []
            for row in rows:
                task = dict(zip(columns, row))
                task['required_roles'] = json.loads(task['required_roles'] or '[]')
                task['required_counts'] = json.loads(task['required_counts'] or '{}')
                
                # Фильтрация по ролям
                if user_roles and task['required_roles']:
                    if not any(role in user_roles for role in task['required_roles']):
                        continue
                        
                tasks.append(task)
            return tasks

    # Методы для работы с чатами
    async def create_chat(self, task_id: int, chat_type: str, participants: List[int], title: str = None) -> int:
        """Создать чат"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                INSERT INTO chats (task_id, chat_type, participants, title)
                VALUES (?, ?, ?, ?)
            ''', (task_id, chat_type, json.dumps(participants), title))
            chat_id = cursor.lastrowid
            await db.commit()
            return chat_id

    async def add_chat_message(self, chat_id: int, user_id: int, message: str, message_type: str = 'text'):
        """Добавить сообщение в чат"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT INTO chat_messages (chat_id, user_id, message, message_type)
                VALUES (?, ?, ?, ?)
            ''', (chat_id, user_id, message, message_type))
            await db.commit()

    async def get_user_chats(self, user_id: int) -> List[Dict[str, Any]]:
        """Получить чаты пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                SELECT c.*, t.title as task_title 
                FROM chats c
                LEFT JOIN tasks t ON c.task_id = t.id
                WHERE c.participants LIKE ? AND c.is_active = 1
                ORDER BY c.created_date DESC
            ''', (f'%{user_id}%',))
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            chats = []
            for row in rows:
                chat = dict(zip(columns, row))
                chat['participants'] = json.loads(chat['participants'])
                if user_id in chat['participants']:
                    chats.append(chat)
            return chats

    # Методы для работы со спорами
    async def create_dispute(self, task_id: int, initiated_by: int, dispute_type: str, description: str) -> int:
        """Создать спор"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                INSERT INTO disputes (task_id, initiated_by, dispute_type, description)
                VALUES (?, ?, ?, ?)
            ''', (task_id, initiated_by, dispute_type, description))
            dispute_id = cursor.lastrowid
            await db.commit()
            return dispute_id

    async def get_active_disputes(self) -> List[Dict[str, Any]]:
        """Получить активные споры"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                SELECT d.*, t.title as task_title, u.first_name as initiator_name
                FROM disputes d
                LEFT JOIN tasks t ON d.task_id = t.id
                LEFT JOIN users u ON d.initiated_by = u.user_id
                WHERE d.status = 'open'
                ORDER BY d.created_date ASC
            ''')
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]

    # Остальные методы (напоминания, отклики и т.д.)
    async def add_response(self, user_id: int, task_id: int):
        """Добавить отклик на задание"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT OR IGNORE INTO responses (user_id, task_id)
                VALUES (?, ?)
            ''', (user_id, task_id))
            await db.commit()

    async def get_user_responses(self, user_id: int) -> List[Dict[str, Any]]:
        """Получить отклики пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                SELECT r.*, t.title, t.location, t.start_date, t.price_worker, t.status as task_status
                FROM responses r
                JOIN tasks t ON r.task_id = t.id
                WHERE r.user_id = ?
                ORDER BY r.response_date DESC
            ''', (user_id,))
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]

    async def add_reminder(self, user_id: int, title: str, description: str, reminder_date: datetime):
        """Добавить напоминание"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT INTO reminders (user_id, title, description, reminder_date)
                VALUES (?, ?, ?, ?)
            ''', (user_id, title, description, reminder_date))
            await db.commit()

    async def get_user_reminders(self, user_id: int) -> List[Dict[str, Any]]:
        """Получить напоминания пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('''
                SELECT * FROM reminders 
                WHERE user_id = ? AND reminder_date > datetime('now')
                ORDER BY reminder_date ASC
            ''', (user_id,))
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]