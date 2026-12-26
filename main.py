
import tkinter as tk

from database import ReminderDatabase
from notifications import NotificationManager
from gui import ReminderApp


def main():
    root = tk.Tk()

    database = ReminderDatabase()
    notification_manager = NotificationManager(root, database)

    app = ReminderApp(root, database, notification_manager)
    app.run()


if __name__ == "__main__":
    main()
