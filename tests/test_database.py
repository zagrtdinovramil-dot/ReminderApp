
import unittest
from datetime import datetime, timedelta

from database import ReminderDatabase


class TestReminderDatabase(unittest.TestCase):

    def setUp(self):
        # Для каждого теста создаётся отдельная БД в памяти.
        self.db = ReminderDatabase(":memory:")

    def tearDown(self):
        self.db.close()

    def test_add_and_get_reminder(self):
        reminder_id = self.db.add_reminder(
            "Проверить оборудование",
            "Плановая проверка",
            datetime(2027, 1, 10, 12, 0, 0)
        )

        reminder = self.db.get_reminder_by_id(reminder_id)

        self.assertIsNotNone(reminder)
        self.assertEqual(reminder["title"], "Проверить оборудование")
        self.assertEqual(reminder["status"], "Ожидает")
        self.assertEqual(reminder["notified"], 0)

    def test_empty_title_is_rejected(self):
        with self.assertRaises(ValueError):
            self.db.add_reminder(
                "   ",
                "",
                datetime(2027, 1, 10, 12, 0, 0)
            )

    def test_update_status(self):
        reminder_id = self.db.add_reminder(
            "Тест",
            "",
            datetime(2027, 1, 10, 12, 0, 0)
        )

        result = self.db.update_status(reminder_id, "Готово")

        self.assertTrue(result)
        self.assertEqual(
            self.db.get_reminder_by_id(reminder_id)["status"],
            "Готово"
        )

    def test_due_reminders(self):
        now = datetime(2027, 1, 10, 12, 0, 0)

        self.db.add_reminder(
            "Наступившее напоминание",
            "",
            now
        )

        reminders = self.db.get_due_reminders(now)

        self.assertEqual(len(reminders), 1)

    def test_mark_notified(self):
        reminder_id = self.db.add_reminder(
            "Уведомление",
            "",
            datetime(2027, 1, 10, 12, 0, 0)
        )

        self.assertTrue(self.db.mark_notified(reminder_id))
        self.assertFalse(self.db.mark_notified(reminder_id))

    def test_mark_overdue(self):
        now = datetime(2027, 1, 10, 12, 0, 0)
        due_at = now - timedelta(minutes=2)

        reminder_id = self.db.add_reminder(
            "Просроченное",
            "",
            due_at
        )

        count = self.db.mark_overdue(now)

        self.assertEqual(count, 1)
        self.assertEqual(
            self.db.get_reminder_by_id(reminder_id)["status"],
            "Просрочено"
        )

    def test_delete_reminder(self):
        reminder_id = self.db.add_reminder(
            "Удалить",
            "",
            datetime(2027, 1, 10, 12, 0, 0)
        )

        self.assertTrue(self.db.delete_reminder(reminder_id))
        self.assertIsNone(self.db.get_reminder_by_id(reminder_id))

    def test_reminders_count(self):
        self.db.add_reminder(
            "Первое",
            "",
            datetime(2027, 1, 10, 12, 0, 0)
        )

        self.db.add_reminder(
            "Второе",
            "",
            datetime(2027, 1, 11, 12, 0, 0)
        )

        counts = self.db.get_reminders_count()

        self.assertEqual(counts["Ожидает"], 2)
        self.assertEqual(counts["Готово"], 0)


if __name__ == "__main__":
    unittest.main()
