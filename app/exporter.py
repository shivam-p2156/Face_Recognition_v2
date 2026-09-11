"""
exporter.py — Export attendance data to Excel (.xlsx) and CSV.
Uses openpyxl for Excel with formatting.
"""

import csv
import os
from datetime import datetime

try:
    import openpyxl
    from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side,
                                  GradientFill)
    from openpyxl.utils import get_column_letter
    from openpyxl.chart import BarChart, Reference
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False

from app import database as db

EXPORT_DIR = os.path.join(os.path.dirname(__file__), "..", "exports")


def _ensure_export_dir():
    os.makedirs(EXPORT_DIR, exist_ok=True)
    return EXPORT_DIR


def _header_style(ws, row, headers, bg="1F4E79"):
    fill   = PatternFill("solid", fgColor=bg)
    font   = Font(bold=True, color="FFFFFF", size=11)
    border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.fill, cell.font, cell.border = fill, font, border
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _data_row(ws, row, values, alt=False):
    fill   = PatternFill("solid", fgColor="EBF3FB" if alt else "FFFFFF")
    border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )
    for col, v in enumerate(values, 1):
        cell = ws.cell(row=row, column=col, value=v)
        cell.fill, cell.border = fill, border
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _auto_width(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                max_len = max(max_len, len(str(cell.value or "")))
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max_len + 4, 40)


# ── Daily Attendance Excel ─────────────────────────────────────────────────────

def export_daily_excel(date_filter=None, subject_id=None) -> str:
    if not EXCEL_AVAILABLE:
        raise RuntimeError("openpyxl not installed. Run: pip install openpyxl")

    records = db.get_attendance(date_filter, subject_id)
    date_str = date_filter or datetime.now().strftime("%Y-%m-%d")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Attendance"

    # Title
    ws.merge_cells("A1:F1")
    title_cell = ws["A1"]
    title_cell.value = f"Attendance Report — {date_str}"
    title_cell.font  = Font(bold=True, size=14, color="1F4E79")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    title_cell.fill = PatternFill("solid", fgColor="D6E4F0")
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:F2")
    ws["A2"].value = f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ws["A2"].font  = Font(italic=True, size=10, color="555555")
    ws["A2"].alignment = Alignment(horizontal="center")

    headers = ["#", "Student Name", "Roll No", "Subject", "Date", "Time"]
    _header_style(ws, 3, headers)

    for i, rec in enumerate(records, 1):
        _data_row(ws, i + 3,
                  [i, rec["name"], rec["roll_no"],
                   rec.get("subject", "—"), rec["date"], rec["time"]],
                  alt=(i % 2 == 0))

    # Summary row
    summary_row = len(records) + 5
    ws.cell(row=summary_row, column=1, value="Total Present")
    ws.cell(row=summary_row, column=1).font = Font(bold=True, color="1F4E79")
    ws.cell(row=summary_row, column=2, value=len(records))
    ws.cell(row=summary_row, column=2).font = Font(bold=True)

    _auto_width(ws)
    _ensure_export_dir()
    filename = os.path.join(EXPORT_DIR, f"attendance_{date_str}.xlsx")
    wb.save(filename)
    return filename


# ── Monthly Report Excel ───────────────────────────────────────────────────────

def export_monthly_excel(year: int, month: int) -> str:
    if not EXCEL_AVAILABLE:
        raise RuntimeError("openpyxl not installed. Run: pip install openpyxl")

    import calendar
    records    = db.get_monthly_report(year, month)
    month_name = calendar.month_name[month]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"{month_name} {year}"

    # Title
    ws.merge_cells("A1:F1")
    ws["A1"].value = f"Monthly Attendance Report — {month_name} {year}"
    ws["A1"].font  = Font(bold=True, size=14, color="1F4E79")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["A1"].fill = PatternFill("solid", fgColor="D6E4F0")
    ws.row_dimensions[1].height = 30

    # Total working days in month
    total_days = len(set(
        r["present"] for r in records if r["present"] > 0
    )) or 1
    ws.merge_cells("A2:F2")
    ws["A2"].value = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Month: {month_name} {year}"
    ws["A2"].font  = Font(italic=True, size=10, color="555555")
    ws["A2"].alignment = Alignment(horizontal="center")

    headers = ["#", "Student Name", "Roll No", "Branch", "Semester", "Days Present"]
    _header_style(ws, 3, headers)

    for i, rec in enumerate(records, 1):
        _data_row(ws, i + 3,
                  [i, rec["name"], rec["roll_no"],
                   rec.get("branch","—"), rec.get("semester","—"), rec["present"]],
                  alt=(i % 2 == 0))

    # Bar chart
    if records:
        chart_sheet = wb.create_sheet("Chart")
        chart_sheet["A1"] = "Student"
        chart_sheet["B1"] = "Days Present"
        for i, rec in enumerate(records, 2):
            chart_sheet.cell(row=i, column=1, value=rec["name"])
            chart_sheet.cell(row=i, column=2, value=rec["present"])

        chart = BarChart()
        chart.type   = "col"
        chart.title  = f"Monthly Attendance — {month_name} {year}"
        chart.y_axis.title = "Days Present"
        chart.x_axis.title = "Students"
        chart.style  = 10
        chart.width  = 25
        chart.height = 15

        data   = Reference(chart_sheet, min_col=2, min_row=1, max_row=len(records)+1)
        cats   = Reference(chart_sheet, min_col=1, min_row=2, max_row=len(records)+1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart_sheet.add_chart(chart, "D2")

    _auto_width(ws)
    _ensure_export_dir()
    filename = os.path.join(EXPORT_DIR, f"monthly_{year}_{month:02d}.xlsx")
    wb.save(filename)
    return filename


# ── Student-wise Report Excel ──────────────────────────────────────────────────

def export_student_excel(user_id: int) -> str:
    if not EXCEL_AVAILABLE:
        raise RuntimeError("openpyxl not installed. Run: pip install openpyxl")

    user    = db.get_user_by_id(user_id)
    if not user:
        raise ValueError("Student not found.")
    report  = db.get_student_report(user_id)
    records = db.get_attendance(subject_id=None)
    student_records = [r for r in records if r["roll_no"] == user["roll_no"]]

    wb = openpyxl.Workbook()

    # ── Sheet 1: Summary ──
    ws1 = wb.active
    ws1.title = "Summary"

    ws1.merge_cells("A1:D1")
    ws1["A1"].value = f"Student Attendance Report — {user['name']}"
    ws1["A1"].font  = Font(bold=True, size=14, color="1F4E79")
    ws1["A1"].alignment = Alignment(horizontal="center")
    ws1["A1"].fill = PatternFill("solid", fgColor="D6E4F0")
    ws1.row_dimensions[1].height = 28

    info = [
        ("Name",      user["name"]),
        ("Roll No",   user["roll_no"]),
        ("Branch",    user.get("branch", "CSE")),
        ("Semester",  user.get("semester", "—")),
        ("Email",     user.get("email", "—")),
    ]
    for i, (k, v) in enumerate(info, 2):
        ws1.cell(row=i, column=1, value=k).font = Font(bold=True, color="1F4E79")
        ws1.cell(row=i, column=2, value=v)

    headers = ["Subject", "Code", "Classes Held", "Present", "Attendance %"]
    _header_style(ws1, 8, headers)
    for i, row in enumerate(report, 1):
        held = row.get("total_classes") or 1
        pct  = round(row["present"] * 100 / held, 1) if held else 0
        color_font = Font(
            color=("00AA00" if pct >= 75 else "CC0000"), bold=True
        )
        _data_row(ws1, i + 8,
                  [row["subject"], row["code"], held, row["present"], f"{pct}%"],
                  alt=(i % 2 == 0))
        ws1.cell(row=i+8, column=5).font = color_font

    # ── Sheet 2: Detailed Records ──
    ws2 = wb.create_sheet("Detailed Records")
    ws2.merge_cells("A1:E1")
    ws2["A1"].value = f"All Attendance Records — {user['name']} ({user['roll_no']})"
    ws2["A1"].font  = Font(bold=True, size=12, color="1F4E79")
    ws2["A1"].alignment = Alignment(horizontal="center")
    ws2["A1"].fill = PatternFill("solid", fgColor="D6E4F0")

    _header_style(ws2, 2, ["#", "Subject", "Date", "Time", "Status"])
    for i, rec in enumerate(student_records, 1):
        _data_row(ws2, i+2,
                  [i, rec.get("subject","—"), rec["date"], rec["time"], rec.get("status","Present")],
                  alt=(i%2==0))

    _auto_width(ws1)
    _auto_width(ws2)
    _ensure_export_dir()
    safe_name = user["roll_no"].replace("/", "_")
    filename  = os.path.join(EXPORT_DIR, f"student_{safe_name}.xlsx")
    wb.save(filename)
    return filename


# ── CSV Export ─────────────────────────────────────────────────────────────────

def export_csv(date_filter=None) -> str:
    records  = db.get_attendance(date_filter)
    date_str = date_filter or "all"
    _ensure_export_dir()
    filename = os.path.join(EXPORT_DIR, f"attendance_{date_str}.csv")
    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Name", "Roll No", "Subject", "Date", "Time", "Status"])
        for r in records:
            writer.writerow([r["name"], r["roll_no"],
                             r.get("subject","—"), r["date"], r["time"],
                             r.get("status","Present")])
    return filename
