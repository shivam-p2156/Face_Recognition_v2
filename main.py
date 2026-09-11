"""
Face Recognition Attendance System v2.0
========================================
Run this file to start the application.
"""

import tkinter as tk
from app.gui import AttendanceApp

if __name__ == "__main__":
    root = tk.Tk()
    app = AttendanceApp(root)
    root.mainloop()
