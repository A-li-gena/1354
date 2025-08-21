from database import Database
from typing import Dict, Any, List
import json

class RatingSystem:
    def __init__(self, db: Database):
        self.db = db

    async def update_user_rating(self, user_id: int, new_rating: float, task_id: int = None):
        """Обновить рейтинг пользователя"""
        user = await self.db.get_user(user_id)
        if not user:
            return False

        current_rating = user.get('rating', 5.0)
        completed_tasks = user.get('completed_tasks', 0)
        
        # Средневзвешенный рейтинг
        if completed_tasks > 0:
            updated_rating = ((current_rating * completed_tasks) + new_rating) / (completed_tasks + 1)
        else:
            updated_rating = new_rating
        
        await self.db.update_user_field(user_id, 'rating', round(updated_rating, 1))
        
        # Проверяем статусы после обновления
        await self.check_and_update_statuses(user_id)
        
        return True

    async def record_task_completion(self, user_id: int, task_id: int, customer_rating: int = None):
        """Записать выполнение задания"""
        # Увеличиваем счетчик выполненных заданий
        user = await self.db.get_user(user_id)
        if not user:
            return False

        completed_tasks = user.get('completed_tasks', 0) + 1
        await self.db.update_user_field(user_id, 'completed_tasks', completed_tasks)
        
        # Обновляем рейтинг если есть оценка
        if customer_rating:
            await self.update_user_rating(user_id, customer_rating, task_id)
        
        # Проверяем бонусы
        await self.check_and_award_bonuses(user_id, completed_tasks)
        
        return True

    async def record_task_skip(self, user_id: int, task_id: int, reason: str = "no_show"):
        """Записать пропуск задания"""
        user = await self.db.get_user(user_id)
        if not user:
            return False

        skipped_tasks = user.get('skipped_tasks', 0) + 1
        await self.db.update_user_field(user_id, 'skipped_tasks', skipped_tasks)
        
        # Проверяем влияние на рейтинг
        max_skips = int(await self.db.get_system_setting('max_skips_before_rating_drop') or '2')
        
        if skipped_tasks >= max_skips:
            current_rating = user.get('rating', 5.0)
            new_rating = max(1.0, current_rating - 0.5)  # Снижаем на 0.5 за каждый пропуск
            await self.db.update_user_field(user_id, 'rating', new_rating)
        
        # Проверяем статусы
        await self.check_and_update_statuses(user_id)
        
        return True

    async def check_and_update_statuses(self, user_id: int):
        """Проверить и обновить статусы пользователя"""
        user = await self.db.get_user(user_id)
        if not user:
            return

        completed_tasks = user.get('completed_tasks', 0)
        rating = user.get('rating', 5.0)
        skipped_tasks = user.get('skipped_tasks', 0)

        # Проверка статуса "Проверенный"
        verified_threshold = int(await self.db.get_system_setting('verified_tasks_threshold') or '10')
        is_verified = (
            completed_tasks >= verified_threshold and 
            rating >= 4.5 and 
            skipped_tasks <= 2
        )
        
        if is_verified != user.get('is_verified', False):
            await self.db.update_user_field(user_id, 'is_verified', is_verified)

        # Проверка статуса "Приоритетный"
        priority_threshold = int(await self.db.get_system_setting('priority_tasks_threshold') or '10')
        is_priority = (
            completed_tasks >= priority_threshold and 
            rating >= 4.8 and 
            skipped_tasks <= 1
        )
        
        if is_priority != user.get('is_priority', False):
            await self.db.update_user_field(user_id, 'is_priority', is_priority)

    async def check_and_award_bonuses(self, user_id: int, completed_tasks: int):
        """Проверить и начислить бонусы"""
        bonus_per_tasks = int(await self.db.get_system_setting('bonus_per_tasks') or '1000')
        
        # Бонус за каждые 5 заданий
        if completed_tasks % 5 == 0:
            await self.award_bonus(user_id, bonus_per_tasks, f"Бонус за {completed_tasks} выполненных заданий")

    async def award_bonus(self, user_id: int, amount: int, description: str):
        """Начислить бонус пользователю"""
        user = await self.db.get_user(user_id)
        if not user:
            return False

        current_bonus = user.get('bonus_balance', 0)
        new_bonus = current_bonus + amount
        await self.db.update_user_field(user_id, 'bonus_balance', new_bonus)
        
        # Записать транзакцию
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            await db.execute('''
                INSERT INTO transactions (user_id, transaction_type, amount, description, status)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, 'bonus', amount, description, 'completed'))
            await db.commit()
        
        return True

    async def get_user_statistics(self, user_id: int) -> Dict[str, Any]:
        """Получить статистику пользователя"""
        user = await self.db.get_user(user_id)
        if not user:
            return {}

        # Получаем доходы за неделю/месяц
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            # Доход за неделю
            cursor = await db.execute('''
                SELECT COALESCE(SUM(amount), 0) FROM transactions 
                WHERE user_id = ? AND transaction_type = 'payment' 
                AND created_date >= date('now', '-7 days')
            ''', (user_id,))
            week_income = (await cursor.fetchone())[0]
            
            # Доход за месяц
            cursor = await db.execute('''
                SELECT COALESCE(SUM(amount), 0) FROM transactions 
                WHERE user_id = ? AND transaction_type = 'payment' 
                AND created_date >= date('now', '-30 days')
            ''', (user_id,))
            month_income = (await cursor.fetchone())[0]
            
            # Среднее время выполнения
            cursor = await db.execute('''
                SELECT AVG(julianday(completed_at) - julianday(response_date)) * 24 as avg_hours
                FROM responses 
                WHERE user_id = ? AND completed = 1 AND completed_at IS NOT NULL
            ''', (user_id,))
            avg_completion_time = (await cursor.fetchone())[0] or 0

        return {
            'user_id': user_id,
            'rating': user.get('rating', 5.0),
            'completed_tasks': user.get('completed_tasks', 0),
            'skipped_tasks': user.get('skipped_tasks', 0),
            'is_verified': user.get('is_verified', False),
            'is_priority': user.get('is_priority', False),
            'balance': user.get('balance', 0),
            'bonus_balance': user.get('bonus_balance', 0),
            'week_income': week_income,
            'month_income': month_income,
            'avg_completion_time': round(avg_completion_time, 1),
            'success_rate': self.calculate_success_rate(user.get('completed_tasks', 0), user.get('skipped_tasks', 0))
        }

    def calculate_success_rate(self, completed: int, skipped: int) -> float:
        """Вычислить процент успешности"""
        total = completed + skipped
        if total == 0:
            return 100.0
        return round((completed / total) * 100, 1)

    async def get_top_performers(self, period: str = 'week', limit: int = 10) -> List[Dict[str, Any]]:
        """Получить топ исполнителей"""
        import aiosqlite
        
        date_filter = {
            'week': "date('now', '-7 days')",
            'month': "date('now', '-30 days')",
            'all': "'1970-01-01'"
        }.get(period, "date('now', '-7 days')")
        
        async with aiosqlite.connect(self.db.db_path) as db:
            cursor = await db.execute(f'''
                SELECT 
                    u.user_id,
                    u.first_name,
                    u.username,
                    u.rating,
                    u.completed_tasks,
                    u.is_verified,
                    u.is_priority,
                    u.roles,
                    COALESCE(SUM(t.amount), 0) as period_income
                FROM users u
                LEFT JOIN transactions t ON u.user_id = t.user_id 
                    AND t.transaction_type = 'payment' 
                    AND t.created_date >= {date_filter}
                WHERE u.user_type = 'worker' AND u.completed_tasks > 0
                GROUP BY u.user_id
                ORDER BY period_income DESC, u.rating DESC, u.completed_tasks DESC
                LIMIT ?
            ''', (limit,))
            
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            
            top_performers = []
            for row in rows:
                performer = dict(zip(columns, row))
                performer['roles'] = json.loads(performer['roles'] or '[]')
                top_performers.append(performer)
            
            return top_performers

    async def generate_user_report(self, user_id: int) -> str:
        """Сгенерировать отчет по пользователю"""
        stats = await self.get_user_statistics(user_id)
        if not stats:
            return "❌ Статистика не найдена"

        report = f"""
📊 <b>Детальная статистика</b>

👤 <b>Пользователь:</b> {stats['user_id']}
⭐ <b>Рейтинг:</b> {stats['rating']}/5.0

📈 <b>Выполнение заданий:</b>
• ✅ Выполнено: {stats['completed_tasks']}
• ❌ Пропущено: {stats['skipped_tasks']}
• 📊 Успешность: {stats['success_rate']}%
• ⏱️ Среднее время: {stats['avg_completion_time']}ч

💰 <b>Доходы:</b>
• 📅 За неделю: {stats['week_income']}₽
• 📅 За месяц: {stats['month_income']}₽
• 💳 Текущий баланс: {stats['balance']}₽
• 🎁 Бонусы: {stats['bonus_balance']}₽

🎯 <b>Статусы:</b>
        """
        
        if stats['is_verified']:
            report += "• ✅ Проверенный\n"
        if stats['is_priority']:
            report += "• 🎯 Приоритетный\n"
        
        if not stats['is_verified'] and not stats['is_priority']:
            report += "• 👤 Обычный пользователь\n"
            
            # Показываем прогресс до статусов
            verified_threshold = int(await self.db.get_system_setting('verified_tasks_threshold') or '10')
            remaining_for_verified = max(0, verified_threshold - stats['completed_tasks'])
            if remaining_for_verified > 0:
                report += f"• До статуса 'Проверенный': {remaining_for_verified} заданий\n"

        return report.strip()

class VacationSystem:
    def __init__(self, db: Database):
        self.db = db

    async def set_vacation(self, user_id: int, start_date: str, end_date: str) -> bool:
        """Установить отпуск"""
        # Проверяем, нет ли активных заданий
        import aiosqlite
        async with aiosqlite.connect(self.db.db_path) as db:
            cursor = await db.execute('''
                SELECT COUNT(*) FROM responses r
                JOIN tasks t ON r.task_id = t.id
                WHERE r.user_id = ? AND r.status = 'accepted' 
                AND t.start_date > datetime('now')
            ''', (user_id,))
            active_tasks = (await cursor.fetchone())[0]
            
            if active_tasks > 0:
                return False  # Есть активные задания

        await self.db.update_user_field(user_id, 'vacation_start', start_date)
        await self.db.update_user_field(user_id, 'vacation_end', end_date)
        
        return True

    async def is_user_on_vacation(self, user_id: int) -> bool:
        """Проверить, в отпуске ли пользователь"""
        user = await self.db.get_user(user_id)
        if not user:
            return False

        start = user.get('vacation_start')
        end = user.get('vacation_end')
        
        if not start or not end:
            return False

        from datetime import datetime, date
        
        try:
            start_date = datetime.strptime(start, '%Y-%m-%d').date()
            end_date = datetime.strptime(end, '%Y-%m-%d').date()
            today = date.today()
            
            return start_date <= today <= end_date
        except:
            return False

    async def end_vacation(self, user_id: int):
        """Завершить отпуск"""
        await self.db.update_user_field(user_id, 'vacation_start', None)
        await self.db.update_user_field(user_id, 'vacation_end', None)

    async def check_vacation_endings(self) -> List[int]:
        """Проверить окончания отпусков"""
        import aiosqlite
        from datetime import date
        
        async with aiosqlite.connect(self.db.db_path) as db:
            cursor = await db.execute('''
                SELECT user_id FROM users 
                WHERE vacation_end IS NOT NULL 
                AND vacation_end <= date('now')
            ''')
            
            ending_users = []
            for row in await cursor.fetchall():
                user_id = row[0]
                await self.end_vacation(user_id)
                ending_users.append(user_id)
            
            return ending_users