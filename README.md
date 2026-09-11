# Face Recognition Attendance System v2.0

## New Features Added
- Admin Login (username + password protected)
- Subject-wise Attendance Marking
- Live Analytics Dashboard with 4 Charts
- Student-wise Attendance Report (Excel)
- Monthly Attendance Report (Excel + Bar Chart)
- Daily Attendance Export (Excel + CSV)
- Low Attendance Alert (< 75%)
- Subject Management (Add / Delete)
- Change Password

## Installation
```bash
pip install -r requirements.txt
```

## Run
```bash
python main.py
```

## Default Login
- Username: admin
- Password: admin123

## Project Division (2 Members)

### Member 1
- Registration module (face_engine.py)
- Attendance marking (attendance tab)
- Database design (database.py)

### Member 2
- Analytics charts (analytics.py)
- Excel/CSV export (exporter.py)
- Reports tab + Admin tab (gui.py)
