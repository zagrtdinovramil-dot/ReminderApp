
import logging
import tkinter as tk
from tkinter import ttk

from windows_toasts import Toast, WindowsToaster


logger = logging.getLogger(__name__)


class NotificationManager:
    """Управление системными и резервными уведомлениями."""

    def __init__(self, root, database, poll_interval_ms=1000):
        self.root = root
        self.database = database
        self.poll_interval_ms = poll_interval_ms

        self._running = False
        self._after_id = None
        self._popup_windows = []

        try:
            self.toaster = WindowsToaster("Напоминания")
            self.toast_available = True
            logger.info("Системные уведомления инициализированы.")
        except Exception:
            self.toaster = None
            self.toast_available = False
            logger.exception("Не удалось инициализировать Windows Toast.")

    def start(self):
        """Запуск периодической проверки напоминаний."""

        if self._running:
            return

        self._running = True
        self._check_reminders()

    def stop(self):
        """Остановка проверки напоминаний."""

        self._running = False

        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass

            self._after_id = None

    def _check_reminders(self):
        """Проверка наступивших напоминаний."""

        if not self._running:
            return

        try:
            # Сначала обрабатываем наступившие напоминания.
            # Это позволяет показать уведомление даже после перерыва
            # в работе приложения.

            reminders = self.database.get_due_reminders()

            for reminder in reminders:
                shown = self._show_notification(
                    reminder["title"],
                    reminder["description"]
                )

                if shown:
                    self.database.mark_notified_and_schedule_next(
                        reminder["id"]
                    )

            # Только после обработки уведомлений обновляем просрочку.
            self.database.mark_overdue()

        except Exception:
            logger.exception("Ошибка при проверке напоминаний.")

        finally:
            if self._running:
                try:
                    self._after_id = self.root.after(
                        self.poll_interval_ms,
                        self._check_reminders
                    )
                except tk.TclError:
                    self._running = False

    def _show_notification(self, title, message):
        """Показ системного уведомления или резервного окна."""

        if self.toast_available and self.toaster is not None:
            try:
                toast = Toast()
                toast.text_fields = [
                    str(title),
                    str(message) if message else "Время напоминания наступило."
                ]

                self.toaster.show_toast(toast)
                logger.info("Системное уведомление отправлено: %s", title)
                return True

            except Exception:
                logger.exception(
                    "Системное уведомление не отправлено. "
                    "Используем резервное окно."
                )

        return self._show_popup(title, message)

    def _show_popup(self, title, message):
        """Резервное всплывающее окно Tkinter."""

        try:
            window = tk.Toplevel(self.root)
            window.title("Напоминание")
            window.geometry("380x170")
            window.resizable(False, False)
            window.attributes("-topmost", True)

            window.update_idletasks()

            screen_width = window.winfo_screenwidth()
            screen_height = window.winfo_screenheight()

            x = screen_width - 400
            y = screen_height - 210

            window.geometry(f"380x170+{x}+{y}")

            frame = ttk.Frame(window, padding=15)
            frame.pack(fill="both", expand=True)

            ttk.Label(
                frame,
                text=str(title),
                font=("Segoe UI", 12, "bold"),
                wraplength=340
            ).pack(anchor="w", pady=(0, 10))

            ttk.Label(
                frame,
                text=str(message) if message else
                "Время напоминания наступило.",
                font=("Segoe UI", 10),
                wraplength=340,
                justify="left"
            ).pack(anchor="w", fill="x", expand=True)

            close_button = ttk.Button(
                frame,
                text="Закрыть",
                command=window.destroy
            )
            close_button.pack(anchor="e", pady=(10, 0))

            self._popup_windows.append(window)

            def close_popup():
                if window in self._popup_windows:
                    self._popup_windows.remove(window)

                try:
                    window.destroy()
                except tk.TclError:
                    pass

            window.protocol("WM_DELETE_WINDOW", close_popup)
            window.after(30000, close_popup)

            window.lift()
            window.focus_force()

            logger.info("Показано резервное окно: %s", title)
            return True

        except Exception:
            logger.exception("Не удалось показать резервное окно.")
            return False

    def show_manual_notification(self, title, message=""):
        """Ручной показ уведомления."""

        return self._show_notification(title, message)

    def test_notification(self):
        """Проверка работы системы уведомлений."""

        return self.show_manual_notification(
            "Проверка напоминаний",
            "Приложение ReminderApp успешно отправляет уведомления."
        )
