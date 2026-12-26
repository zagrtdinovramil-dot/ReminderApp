
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta


class ReminderApp:
    """Главный графический интерфейс ReminderApp."""

    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def __init__(self, root, database, notification_manager):
        self.root = root
        self.database = database
        self.notification_manager = notification_manager

        self.root.title("ReminderApp — Напоминания")
        self.root.geometry("1050x650")
        self.root.minsize(850, 550)

        self.setup_ui()
        self.refresh_reminders()

        self.notification_manager.start()

    def setup_ui(self):
        """Создание элементов интерфейса."""

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        main_frame = ttk.Frame(self.root, padding=12)
        main_frame.pack(fill="both", expand=True)

        # Заголовок
        ttk.Label(
            main_frame,
            text="Мои напоминания",
            font=("Segoe UI", 18, "bold")
        ).pack(anchor="w", pady=(0, 12))

        # Форма добавления
        form = ttk.LabelFrame(
            main_frame,
            text="Новое напоминание",
            padding=10
        )
        form.pack(fill="x", pady=(0, 12))

        ttk.Label(form, text="Название:").grid(
            row=0, column=0, sticky="w", padx=5, pady=5
        )

        self.title_entry = ttk.Entry(form, width=55)
        self.title_entry.grid(
            row=0, column=1, columnspan=3,
            sticky="ew", padx=5, pady=5
        )

        ttk.Label(form, text="Описание:").grid(
            row=1, column=0, sticky="w", padx=5, pady=5
        )

        self.description_entry = ttk.Entry(form, width=55)
        self.description_entry.grid(
            row=1, column=1, columnspan=3,
            sticky="ew", padx=5, pady=5
        )

        ttk.Label(form, text="Дата (ГГГГ-ММ-ДД):").grid(
            row=2, column=0, sticky="w", padx=5, pady=5
        )

        default_time = datetime.now() + timedelta(minutes=5)

        self.date_entry = ttk.Entry(form, width=18)
        self.date_entry.grid(
            row=2, column=1, sticky="w", padx=5, pady=5
        )
        self.date_entry.insert(
            0, default_time.strftime("%Y-%m-%d")
        )

        ttk.Label(form, text="Время (ЧЧ:ММ):").grid(
            row=2, column=2, sticky="w", padx=5, pady=5
        )

        self.time_entry = ttk.Entry(form, width=10)
        self.time_entry.grid(
            row=2, column=3, sticky="w", padx=5, pady=5
        )
        self.time_entry.insert(
            0, default_time.strftime("%H:%M")
        )

        # Быстрые интервалы
        quick_frame = ttk.Frame(form)
        quick_frame.grid(
            row=3, column=1, columnspan=3,
            sticky="w", padx=5, pady=5
        )

        ttk.Label(
            quick_frame,
            text="Быстрое напоминание:"
        ).pack(side="left", padx=(0, 8))

        for minutes in (1, 5, 15):
            ttk.Button(
                quick_frame,
                text=f"{minutes} мин.",
                command=lambda m=minutes: self.set_quick_time(m)
            ).pack(side="left", padx=3)

        ttk.Button(
            form,
            text="Добавить напоминание",
            command=self.add_reminder
        ).grid(
            row=4, column=1, sticky="w",
            padx=5, pady=(8, 3)
        )

        form.columnconfigure(1, weight=1)

        # Панель фильтрации
        filter_frame = ttk.Frame(main_frame)
        filter_frame.pack(fill="x", pady=(0, 8))

        ttk.Label(
            filter_frame,
            text="Фильтр по статусу:"
        ).pack(side="left", padx=(0, 8))

        self.status_filter = ttk.Combobox(
            filter_frame,
            state="readonly",
            width=18,
            values=[
                "Все",
                "Ожидает",
                "Готово",
                "Просрочено",
                "Отменено"
            ]
        )
        self.status_filter.set("Все")
        self.status_filter.pack(side="left")
        self.status_filter.bind(
            "<<ComboboxSelected>>",
            lambda event: self.refresh_reminders()
        )

        ttk.Button(
            filter_frame,
            text="Обновить",
            command=self.refresh_reminders
        ).pack(side="left", padx=8)

        # Таблица напоминаний
        table_frame = ttk.Frame(main_frame)
        table_frame.pack(fill="both", expand=True)

        columns = (
            "id",
            "title",
            "due_at",
            "status"
        )

        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        self.tree.heading("id", text="№")
        self.tree.heading("title", text="Название")
        self.tree.heading("due_at", text="Дата и время")
        self.tree.heading("status", text="Статус")

        self.tree.column("id", width=55, anchor="center")
        self.tree.column("title", width=450)
        self.tree.column("due_at", width=180, anchor="center")
        self.tree.column("status", width=130, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind(
            "<Double-1>",
            self.on_double_click
        )

        # Кнопки управления
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.pack(fill="x", pady=12)

        ttk.Button(
            buttons_frame,
            text="Готово",
            command=self.mark_as_done
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons_frame,
            text="Отменить",
            command=self.cancel_reminder
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons_frame,
            text="Удалить",
            command=self.delete_reminder
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons_frame,
            text="Тест уведомления",
            command=self.test_notification
        ).pack(side="right", padx=3)

        # Строка состояния
        self.status_bar = ttk.Label(
            main_frame,
            text="Готово",
            relief="sunken",
            anchor="w",
            padding=5
        )
        self.status_bar.pack(fill="x")

    def update_status_bar(self):
        """Обновление информации о количестве записей."""

        counts = self.database.get_reminders_count()

        total = sum(counts.values())

        self.status_bar.config(
            text=(
                f"Всего: {total} | "
                f"Ожидает: {counts['Ожидает']} | "
                f"Готово: {counts['Готово']} | "
                f"Просрочено: {counts['Просрочено']} | "
                f"Отменено: {counts['Отменено']}"
            )
        )

    def test_notification(self):
        """Проверка системы уведомлений."""

        result = self.notification_manager.test_notification()

        if not result:
            messagebox.showerror(
                "Ошибка",
                "Не удалось показать уведомление."
            )

    def set_quick_time(self, minutes):
        """Установка времени через быстрые кнопки."""

        target = datetime.now() + timedelta(minutes=minutes)

        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(
            0, target.strftime("%Y-%m-%d")
        )

        self.time_entry.delete(0, tk.END)
        self.time_entry.insert(
            0, target.strftime("%H:%M")
        )

    def add_reminder(self):
        """Добавление нового напоминания."""

        title = self.title_entry.get().strip()
        description = self.description_entry.get().strip()

        if not title:
            messagebox.showwarning(
                "Проверка данных",
                "Введите название напоминания."
            )
            return

        try:
            due_at = datetime.strptime(
                f"{self.date_entry.get().strip()} "
                f"{self.time_entry.get().strip()}",
                "%Y-%m-%d %H:%M"
            )

            if due_at <= datetime.now():
                messagebox.showwarning(
                    "Проверка времени",
                    "Укажите время в будущем."
                )
                return

            reminder_id = self.database.add_reminder(
                title,
                description,
                due_at
            )

            self.title_entry.delete(0, tk.END)
            self.description_entry.delete(0, tk.END)

            self.refresh_reminders()

            messagebox.showinfo(
                "Готово",
                f"Напоминание №{reminder_id} добавлено."
            )

        except ValueError as error:
            messagebox.showerror(
                "Ошибка данных",
                str(error)
            )

    def refresh_reminders(self):
        """Обновление списка напоминаний."""

        for item in self.tree.get_children():
            self.tree.delete(item)

        selected_status = self.status_filter.get()

        if selected_status == "Все":
            reminders = self.database.get_all_reminders()
        else:
            reminders = self.database.get_all_reminders(
                selected_status
            )

        for reminder in reminders:
            self.tree.insert(
                "",
                "end",
                iid=str(reminder["id"]),
                values=(
                    reminder["id"],
                    reminder["title"],
                    reminder["due_at"],
                    reminder["status"]
                )
            )

        self.update_status_bar()

    def _get_selected_reminder_id(self):
        """Получение ID выбранного напоминания."""

        selected = self.tree.selection()

        if not selected:
            messagebox.showwarning(
                "Выбор напоминания",
                "Сначала выберите напоминание в списке."
            )
            return None

        return int(selected[0])

    def mark_as_done(self):
        """Отметка напоминания как выполненного."""

        reminder_id = self._get_selected_reminder_id()

        if reminder_id is None:
            return

        reminder = self.database.get_reminder_by_id(reminder_id)

        if reminder is None or reminder["status"] != "Ожидает":
            messagebox.showwarning(
                "Изменение статуса",
                "Выполнить можно только ожидающее напоминание."
            )
            return

        self.database.update_status(reminder_id, "Готово")
        self.refresh_reminders()

    def cancel_reminder(self):
        """Отмена ожидающего напоминания."""

        reminder_id = self._get_selected_reminder_id()

        if reminder_id is None:
            return

        reminder = self.database.get_reminder_by_id(reminder_id)

        if reminder is None or reminder["status"] != "Ожидает":
            messagebox.showwarning(
                "Отмена",
                "Отменить можно только ожидающее напоминание."
            )
            return

        self.database.update_status(reminder_id, "Отменено")
        self.refresh_reminders()

    def delete_reminder(self):
        """Удаление выбранного напоминания."""

        reminder_id = self._get_selected_reminder_id()

        if reminder_id is None:
            return

        confirmed = messagebox.askyesno(
            "Подтверждение",
            "Удалить выбранное напоминание без возможности восстановления?"
        )

        if not confirmed:
            return

        self.database.delete_reminder(reminder_id)
        self.refresh_reminders()

    def on_double_click(self, event=None):
        """Просмотр подробностей напоминания."""

        reminder_id = self._get_selected_reminder_id()

        if reminder_id is None:
            return

        reminder = self.database.get_reminder_by_id(reminder_id)

        if reminder is None:
            messagebox.showwarning(
                "Напоминание",
                "Запись не найдена."
            )
            self.refresh_reminders()
            return

        messagebox.showinfo(
            "Подробности напоминания",
            (
                f"Номер: {reminder['id']}\n"
                f"Название: {reminder['title']}\n\n"
                f"Описание: {reminder['description']}\n\n"
                f"Дата и время: {reminder['due_at']}\n"
                f"Статус: {reminder['status']}\n"
                f"Создано: {reminder['created_at']}\n"
                f"Уведомление отправлено: "
                f"{'Да' if reminder['notified'] else 'Нет'}"
            )
        )

    def on_closing(self):
        """Корректное закрытие приложения."""

        confirmed = messagebox.askyesno(
            "Выход",
            "Закрыть приложение ReminderApp?"
        )

        if not confirmed:
            return

        self.notification_manager.stop()
        self.database.close()
        self.root.destroy()

    def run(self):
        """Запуск главного цикла Tkinter."""

        self.root.mainloop()
