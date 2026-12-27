import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
import calendar


class ReminderDatabase:
    """Управление локальной базой данных напоминаний."""

    STATUSES = {
        "Ожидает",
        "Готово",
        "Просрочено",
        "Отменено",
    }

    FINAL_STATUSES = {
        "Готово",
        "Отменено",
        "Просрочено",
    }

    REPEAT_TYPES = {
        "none",
        "daily",
        "weekly",
        "monthly",
    }

    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def __init__(self, db_path=None):
        if db_path is None:
            project_dir = Path(__file__).resolve().parent
            db_path = project_dir / "data" / "reminders.db"

        self.db_path = str(db_path)

        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(
                parents=True,
                exist_ok=True
            )

        self.connection = sqlite3.connect(
            self.db_path,
            timeout=10
        )
        self.connection.row_factory = sqlite3.Row

        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA busy_timeout = 10000")

        self.initdatabase()

    def initdatabase(self):
        """Создание таблицы и безопасная миграция старой базы."""

        with self.connection:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    due_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Ожидает',
                    created_at TEXT NOT NULL,
                    notified INTEGER NOT NULL DEFAULT 0
                        CHECK (notified IN (0, 1))
                )
            """)

            columns = {
                row["name"]
                for row in self.connection.execute(
                    "PRAGMA table_info(reminders)"
                ).fetchall()
            }

            if "repeat_type" not in columns:
                self.connection.execute("""
                    ALTER TABLE reminders
                    ADD COLUMN repeat_type TEXT NOT NULL DEFAULT 'none'
                """)

            if "series_id" not in columns:
                self.connection.execute("""
                    ALTER TABLE reminders
                    ADD COLUMN series_id INTEGER
                """)

            self.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_reminders_due_status
                ON reminders (status, due_at)
            """)

            self.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_reminders_series
                ON reminders (series_id)
            """)

    @staticmethod
    def _current_time():
        return datetime.now().replace(microsecond=0)

    @classmethod
    def _validate_datetime(cls, value):
        """Проверка и нормализация даты напоминания."""

        if isinstance(value, datetime):
            return value.replace(microsecond=0).strftime(
                cls.DATE_FORMAT
            )

        try:
            parsed = datetime.strptime(
                str(value),
                cls.DATE_FORMAT
            )
            return parsed.strftime(cls.DATE_FORMAT)
        except ValueError as error:
            raise ValueError(
                "Дата должна иметь формат ГГГГ-ММ-ДД ЧЧ:ММ:СС"
            ) from error

    @classmethod
    def _validate_repeat_type(cls, repeat_type):
        """Проверка типа повторения."""

        if repeat_type not in cls.REPEAT_TYPES:
            raise ValueError(
                "Неизвестный тип повторения. "
                "Допустимые значения: none, daily, weekly, monthly."
            )

        return repeat_type

    @classmethod
    def _next_month(cls, value):
        """Перенос даты на следующий месяц с учётом его длины."""

        if value.month == 12:
            year = value.year + 1
            month = 1
        else:
            year = value.year
            month = value.month + 1

        last_day = calendar.monthrange(year, month)[1]
        day = min(value.day, last_day)

        return value.replace(
            year=year,
            month=month,
            day=day
        )
    
    @classmethod
    def _calculate_next_due(
        cls,
        due_at,
        repeat_type,
        now,
        anchor_day=None
    ):        
        """Расчёт ближайшей будущей даты повторения."""

        due = datetime.strptime(due_at, cls.DATE_FORMAT)

        if repeat_type == "daily":
            steps = (now - due) // timedelta(days=1) + 1
            return due + timedelta(days=steps)

        if repeat_type == "weekly":
            steps = (now - due) // timedelta(days=7) + 1
            return due + timedelta(days=steps * 7)

        if repeat_type == "monthly":
            if anchor_day is None:
                anchor_day = due.day

            year = now.year
            month = now.month

            last_day = calendar.monthrange(year, month)[1]
            day = min(anchor_day, last_day)

            next_due = due.replace(
                year=year,
                month=month,
                day=day
            )

            if next_due <= now:
                if month == 12:
                    year += 1
                    month = 1
                else:
                    month += 1

                last_day = calendar.monthrange(year, month)[1]
                day = min(anchor_day, last_day)

                next_due = due.replace(
                    year=year,
                    month=month,
                    day=day
                )

            return next_due

        return None
    
    def add_reminder(
        self,
        title,
        description,
        due_at,
        repeat_type="none"
    ):
        """Добавление нового одноразового или повторяющегося напоминания."""

        title = str(title).strip()
        description = str(description or "").strip()
        due_at = self._validate_datetime(due_at)
        repeat_type = self._validate_repeat_type(repeat_type)

        if not title:
            raise ValueError(
                "Название напоминания не может быть пустым."
            )

        if len(title) > 200:
            raise ValueError(
                "Название не должно превышать 200 символов."
            )

        if len(description) > 5000:
            raise ValueError(
                "Описание не должно превышать 5000 символов."
            )

        created_at = self._current_time().strftime(self.DATE_FORMAT)

        with self.connection:
            cursor = self.connection.execute("""
                INSERT INTO reminders (
                    title,
                    description,
                    due_at,
                    status,
                    created_at,
                    repeat_type
                )
                VALUES (?, ?, ?, 'Ожидает', ?, ?)
            """, (
                title,
                description,
                due_at,
                created_at,
                repeat_type
            ))

            reminder_id = cursor.lastrowid

            if repeat_type != "none":
                self.connection.execute("""
                    UPDATE reminders
                    SET series_id = ?
                    WHERE id = ?
                """, (reminder_id, reminder_id))

        return reminder_id

    def create_quick_reminder(
        self,
        reminder_id,
        minutes=30,
        now=None
    ):
        """Создание копии выбранного напоминания через заданное время."""

        if (
            isinstance(minutes, bool)
            or not isinstance(minutes, int)
            or minutes <= 0
        ):
            raise ValueError(
                "Интервал должен быть положительным целым числом минут."
            )

        if now is None:
            now = self._current_time()

        now = datetime.strptime(
            self._validate_datetime(now),
            self.DATE_FORMAT
        )

        with self.connection:
            source = self.connection.execute("""
                SELECT title, description
                FROM reminders
                WHERE id = ?
            """, (reminder_id,)).fetchone()

            if source is None:
                return None

            due_at = (now + timedelta(minutes=minutes)).strftime(
                self.DATE_FORMAT
            )
            created_at = now.strftime(self.DATE_FORMAT)

            cursor = self.connection.execute("""
                INSERT INTO reminders (
                    title,
                    description,
                    due_at,
                    status,
                    created_at,
                    repeat_type
                )
                VALUES (?, ?, ?, 'Ожидает', ?, 'none')
            """, (
                source["title"],
                source["description"],
                due_at,
                created_at
            ))

        return cursor.lastrowid

    def get_all_reminders(self, status=None):
        """Получение всех напоминаний или фильтрация по статусу."""

        if status is not None:
            if status not in self.STATUSES:
                raise ValueError(
                    "Неизвестный статус напоминания."
                )

            cursor = self.connection.execute("""
                SELECT * FROM reminders
                WHERE status = ?
                ORDER BY due_at ASC, id ASC
            """, (status,))
        else:
            cursor = self.connection.execute("""
                SELECT * FROM reminders
                ORDER BY due_at ASC, id ASC
            """)

        return [dict(row) for row in cursor.fetchall()]

    def get_due_reminders(self, now=None):
        """Получение ожидающих напоминаний, время которых наступило."""

        if now is None:
            now = self._current_time()

        now = self._validate_datetime(now)

        cursor = self.connection.execute("""
            SELECT * FROM reminders
            WHERE status = 'Ожидает'
              AND notified = 0
              AND due_at <= ?
            ORDER BY due_at ASC, id ASC
        """, (now,))

        return [dict(row) for row in cursor.fetchall()]

    def mark_notified_and_schedule_next(self, reminder_id, now=None):
        """
        Атомарная обработка напоминания после показа уведомления.

        Помечает текущую запись как обработанную и при необходимости
        создаёт следующий экземпляр повторения.
        """

        if now is None:
            now = self._current_time()

        now = datetime.strptime(
            self._validate_datetime(now),
            self.DATE_FORMAT
        )

        now_text = now.strftime(self.DATE_FORMAT)

        with self.connection:
            reminder = self.connection.execute("""
                SELECT *
                FROM reminders
                WHERE id = ?
                  AND status = 'Ожидает'
                  AND notified = 0
                  AND due_at <= ?
            """, (reminder_id, now_text)).fetchone()

            if reminder is None:
                return False

            cursor = self.connection.execute("""
                UPDATE reminders
                SET notified = 1
                WHERE id = ?
                  AND status = 'Ожидает'
                  AND notified = 0
            """, (reminder_id,))

            if cursor.rowcount != 1:
                return False

            repeat_type = reminder["repeat_type"] or "none"

            if repeat_type == "none":
                return True

            repeat_type = self._validate_repeat_type(repeat_type)

            series_id = reminder["series_id"]

            if series_id is None:
                series_id = reminder["id"]

            original_reminder = self.connection.execute("""
                SELECT due_at
                FROM reminders
                WHERE id = ?
            """, (series_id,)).fetchone()

            if original_reminder is None:
                raise ValueError(
                    "Не найдена исходная запись серии повторений."
                )

            anchor_day = datetime.strptime(
                original_reminder["due_at"],
                self.DATE_FORMAT
            ).day

            next_due = self._calculate_next_due(
                reminder["due_at"],
                repeat_type,
                now,
                anchor_day
            )

            if next_due is None:
                return True

        

            self.connection.execute("""
                INSERT INTO reminders (
                    title,
                    description,
                    due_at,
                    status,
                    created_at,
                    notified,
                    repeat_type,
                    series_id
                )
                VALUES (?, ?, ?, 'Ожидает', ?, 0, ?, ?)
            """, (
                reminder["title"],
                reminder["description"],
                next_due.strftime(self.DATE_FORMAT),
                now_text,
                repeat_type,
                series_id
            ))

        return True

    @staticmethod
    def sort_by_due_time(reminders):
        """Сортировка списка напоминаний по времени срабатывания."""

        return sorted(
            reminders,
            key=lambda reminder: (
                reminder["due_at"],
                reminder["id"]
            )
        )

    def update_status(self, reminder_id, status):
        """Изменение статуса напоминания."""

        if status not in self.STATUSES:
            raise ValueError(
                "Неизвестный статус напоминания."
            )

        with self.connection:
            cursor = self.connection.execute("""
                UPDATE reminders
                SET status = ?
                WHERE id = ?
            """, (status, reminder_id))

        return cursor.rowcount > 0

    def mark_notified(self, reminder_id):
        """Фиксация факта отправки уведомления."""

        with self.connection:
            cursor = self.connection.execute("""
                UPDATE reminders
                SET notified = 1
                WHERE id = ?
                  AND status = 'Ожидает'
                  AND notified = 0
            """, (reminder_id,))

        return cursor.rowcount > 0

    def delete_reminder(self, reminder_id):
        """Удаление напоминания."""

        with self.connection:
            cursor = self.connection.execute("""
                DELETE FROM reminders
                WHERE id = ?
            """, (reminder_id,))

        return cursor.rowcount > 0

    def mark_overdue(self, now=None):
        """Просрочка, если срок прошёл более чем на минуту."""

        if now is None:
            now = self._current_time()

        now = self._validate_datetime(now)

        overdue_time = (
            datetime.strptime(now, self.DATE_FORMAT)
            - timedelta(minutes=1)
        ).strftime(self.DATE_FORMAT)

        with self.connection:
            cursor = self.connection.execute("""
                UPDATE reminders
                SET status = 'Просрочено'
                WHERE status = 'Ожидает'
                  AND due_at <= ?
            """, (overdue_time,))

        return cursor.rowcount

    def get_reminder_by_id(self, reminder_id):
        """Получение одного напоминания по идентификатору."""

        cursor = self.connection.execute("""
            SELECT * FROM reminders
            WHERE id = ?
        """, (reminder_id,))

        row = cursor.fetchone()
        return dict(row) if row else None

    def get_reminders_count(self):
        """Количество напоминаний по каждому статусу."""

        cursor = self.connection.execute("""
            SELECT status, COUNT(*) AS count
            FROM reminders
            GROUP BY status
        """)

        counts = {
            status: 0
            for status in self.STATUSES
        }

        for row in cursor.fetchall():
            counts[row["status"]] = row["count"]

        return counts

    def close(self):
        """Закрытие соединения с базой данных."""

        if self.connection:
            self.connection.close()
            self.connection = None