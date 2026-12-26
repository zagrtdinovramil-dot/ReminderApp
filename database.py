
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path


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
        """Создание таблицы при первом запуске."""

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

            self.connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_reminders_due_status
                ON reminders (status, due_at)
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

    def add_reminder(self, title, description, due_at):
        """Добавление нового напоминания."""

        title = str(title).strip()
        description = str(description or "").strip()
        due_at = self._validate_datetime(due_at)

        if not title:
            raise ValueError("Название напоминания не может быть пустым.")

        if len(title) > 200:
            raise ValueError("Название не должно превышать 200 символов.")

        if len(description) > 5000:
            raise ValueError("Описание не должно превышать 5000 символов.")

        created_at = self._current_time().strftime(self.DATE_FORMAT)

        with self.connection:
            cursor = self.connection.execute("""
                INSERT INTO reminders (
                    title,
                    description,
                    due_at,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, 'Ожидает', ?)
            """, (title, description, due_at, created_at))

        return cursor.lastrowid

    def get_all_reminders(self, status=None):
        """Получение всех напоминаний или фильтрация по статусу."""

        if status is not None:
            if status not in self.STATUSES:
                raise ValueError("Неизвестный статус напоминания.")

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
            raise ValueError("Неизвестный статус напоминания.")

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

        counts = {status: 0 for status in self.STATUSES}

        for row in cursor.fetchall():
            counts[row["status"]] = row["count"]

        return counts

    def close(self):
        """Закрытие соединения с базой данных."""

        if self.connection:
            self.connection.close()
            self.connection = None
