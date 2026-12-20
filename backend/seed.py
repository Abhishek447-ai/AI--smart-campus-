import os
import sys
import random
import importlib
from datetime import datetime, timedelta

try:
    bcrypt = importlib.import_module("bcrypt")
except ModuleNotFoundError:
    bcrypt = None

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from database.db import get_db

def hash_password(password: str) -> str:
    if bcrypt is None:
        raise RuntimeError("The bcrypt package is required to seed passwords. Install it with 'pip install bcrypt'.")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def seed_db():
    print("Connecting to database...")
    try:
        db = get_db()
    except Exception as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)

    print("Clearing all existing collections...")
    for col in ['users','students','faculty','departments','subjects','attendance','marks',
                'assignments','assignment_submissions','timetable','notices','notifications','ai_analysis']:
        db[col].drop()

    # ── DEPARTMENTS ─────────────────────────────────────────────────────────────
    print("Seeding Departments...")
    dept_data = [
        {"name": "Computer Science & Engineering", "code": "CSE"},
        {"name": "Information Technology",         "code": "IT"},
        {"name": "Electronics & Communication",    "code": "ECE"},
    ]
    dept_ids = {}
    for d in dept_data:
        res = db.departments.insert_one(d)
        dept_ids[d['code']] = str(res.inserted_id)

    # ── SUBJECTS ─────────────────────────────────────────────────────────────────
    print("Seeding Subjects...")
    subject_data = [
        {"name": "Database Management Systems", "code": "CS301", "dept": "CSE"},
        {"name": "Computer Networks",           "code": "CS302", "dept": "CSE"},
        {"name": "Web Technologies",            "code": "IT301", "dept": "IT"},
        {"name": "Software Engineering",        "code": "IT302", "dept": "IT"},
        {"name": "Digital Signal Processing",   "code": "EC301", "dept": "ECE"},
        {"name": "Object Oriented Programming", "code": "CS303", "dept": "CSE"},
    ]
    subject_ids = {}
    for s in subject_data:
        doc = {"name": s["name"], "code": s["code"], "department_id": dept_ids[s["dept"]]}
        res = db.subjects.insert_one(doc)
        subject_ids[s["code"]] = str(res.inserted_id)

    # ── ADMIN ────────────────────────────────────────────────────────────────────
    print("Seeding Admin...")
    db.users.insert_one({
        "email": "admin@smartcampus.com",
        "password": hash_password("Admin@123"),
        "role": "admin", "name": "Campus Administrator"
    })

    # ── FACULTY ──────────────────────────────────────────────────────────────────
    print("Seeding Faculty...")
    faculty_pw = hash_password("Faculty@123")
    faculty_config = [
        {
            "name": "Dr. Ramesh Kumar", "email": "Ramesh@smartcampus.com",
            "phone": "9876543210", "faculty_id": "F101", "dept": "CSE",
            "subjects": [subject_ids["CS301"], subject_ids["CS302"], subject_ids["CS303"]]
        },
        {
            "name": "Prof. Sneha Sharma", "email": "Sneha@smartcampus.com",
            "phone": "8765432109", "faculty_id": "F102", "dept": "IT",
            "subjects": [subject_ids["IT301"], subject_ids["IT302"]]
        },
        {
            "name": "Dr. Anil Mehta", "email": "Anil@smartcampus.com",
            "phone": "7654321098", "faculty_id": "F103", "dept": "ECE",
            "subjects": [subject_ids["EC301"]]
        },
    ]
    faculty_ids = {}
    for f in faculty_config:
        u = db.users.insert_one({"email": f["email"], "password": faculty_pw, "role": "faculty", "name": f["name"]})
        fac_doc = {
            "user_id": str(u.inserted_id), "faculty_id": f["faculty_id"],
            "name": f["name"], "email": f["email"], "phone": f["phone"],
            "department_id": dept_ids[f["dept"]], "assigned_subjects": f["subjects"]
        }
        res = db.faculty.insert_one(fac_doc)
        faculty_ids[f["faculty_id"]] = str(res.inserted_id)

    # ── STUDENTS ──────────────────────────────────────────────────────────────────
    print("Seeding Students (varied performance levels)...")
    student_pw = hash_password("Student@123")
    student_config = [
        # HIGH performers
        {"sid": "S101", "name": "Rahul Verma",    "email": "Rahul@smartcampus.com",    "phone": "9001001001", "dept": "CSE", "perf": "high"},
        {"sid": "S102", "name": "Aditya Sharma",  "email": "aditya@smartcampus.com",     "phone": "9001001002", "dept": "CSE", "perf": "high"},
        # AVERAGE performers
        {"sid": "S103", "name": "Kavitha Nair",   "email": "kavitha@smartcampus.com",    "phone": "9001001003", "dept": "CSE", "perf": "average"},
        {"sid": "S104", "name": "Vikram Singh",   "email": "vikram@smartcampus.com",     "phone": "9001001004", "dept": "IT",  "perf": "average"},
        {"sid": "S105", "name": "Ananya Sen",     "email": "ananya@smartcampus.com",     "phone": "9001001005", "dept": "IT",  "perf": "average"},
        {"sid": "S106", "name": "Rohan Gupta",    "email": "rohan@smartcampus.com",      "phone": "9001001006", "dept": "IT",  "perf": "average"},
        # LOW / AT-RISK performers
        {"sid": "S107", "name": "Priya Patel",    "email": "priya@smartcampus.com",      "phone": "9001001007", "dept": "CSE", "perf": "low"},
        {"sid": "S108", "name": "Karan Malhotra", "email": "karan@smartcampus.com",      "phone": "9001001008", "dept": "IT",  "perf": "low"},
        {"sid": "S109", "name": "Meera Joshi",    "email": "meera@smartcampus.com",      "phone": "9001001009", "dept": "ECE", "perf": "average"},
        {"sid": "S110", "name": "Dev Kapoor",     "email": "dev@smartcampus.com",        "phone": "9001001010", "dept": "ECE", "perf": "low"},
    ]
    students_in_db = []
    for st in student_config:
        u = db.users.insert_one({"email": st["email"], "password": student_pw, "role": "student", "name": st["name"]})
        s_doc = {
            "user_id": str(u.inserted_id), "student_id": st["sid"],
            "name": st["name"], "email": st["email"], "phone": st["phone"],
            "department_id": dept_ids[st["dept"]], "course": "B.Tech",
            "semester": 5, "section": "A" if int(st["sid"][1:]) <= 106 else "B"
        }
        res = db.students.insert_one(s_doc)
        st["_id"] = str(res.inserted_id)
        st["user_id"] = str(u.inserted_id)
        st["dept_code"] = st["dept"]
        students_in_db.append(st)

    # ── ATTENDANCE & MARKS ───────────────────────────────────────────────────────
    print("Seeding Attendance and Marks...")
    today = datetime.now()
    dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(1, 25)]

    perf_config = {
        "high":    {"att": 0.93, "marks_min": 82, "marks_max": 97},
        "average": {"att": 0.80, "marks_min": 62, "marks_max": 79},
        "low":     {"att": 0.58, "marks_min": 32, "marks_max": 54},
    }

    for st in students_in_db:
        random.seed(st["sid"])
        cfg = perf_config[st["perf"]]

        if st["dept_code"] == "CSE":
            subs = [subject_ids["CS301"], subject_ids["CS302"], subject_ids["CS303"]]
        elif st["dept_code"] == "IT":
            subs = [subject_ids["IT301"], subject_ids["IT302"]]
        else:
            subs = [subject_ids["EC301"]]

        for sub_id in subs:
            # Attendance
            for d in dates:
                status = "Present" if random.random() < cfg["att"] else "Absent"
                db.attendance.insert_one({"student_id": st["_id"], "subject_id": sub_id, "date": d, "status": status})

            # Midterm marks
            midterm_score = round(random.uniform(cfg["marks_min"], cfg["marks_max"]), 1)
            db.marks.insert_one({"student_id": st["_id"], "subject_id": sub_id, "exam_type": "Midterm",
                                  "marks_obtained": min(midterm_score, 100.0), "max_marks": 100.0})

            # Quiz marks
            quiz_score = round(random.uniform(cfg["marks_min"] * 0.2, cfg["marks_max"] * 0.2), 1)
            db.marks.insert_one({"student_id": st["_id"], "subject_id": sub_id, "exam_type": "Quiz 1",
                                  "marks_obtained": min(quiz_score, 20.0), "max_marks": 20.0})

    # ── ASSIGNMENTS ───────────────────────────────────────────────────────────────
    print("Seeding Assignments...")
    f101_id = faculty_ids["F101"]
    f102_id = faculty_ids["F102"]
    assignments_data = [
        {
            "subject_id": subject_ids["CS301"], "faculty_id": f101_id,
            "title": "ER Diagram Design", "description": "Design an ER diagram for a hospital management system.",
            "deadline": (today + timedelta(days=5)).strftime('%Y-%m-%d'), "max_marks": 20.0
        },
        {
            "subject_id": subject_ids["CS302"], "faculty_id": f101_id,
            "title": "TCP/IP Protocol Analysis", "description": "Analyze TCP/IP handshake using Wireshark.",
            "deadline": (today - timedelta(days=3)).strftime('%Y-%m-%d'), "max_marks": 15.0  # Overdue
        },
        {
            "subject_id": subject_ids["IT301"], "faculty_id": f102_id,
            "title": "Responsive Portfolio Page", "description": "Build a personal portfolio using HTML5 and CSS3.",
            "deadline": (today + timedelta(days=10)).strftime('%Y-%m-%d'), "max_marks": 25.0
        },
    ]
    assignment_ids = []
    for a in assignments_data:
        res = db.assignments.insert_one(a)
        assignment_ids.append(str(res.inserted_id))

    # Submissions: high performers submit all, average submit some, low submit none/little
    for st in students_in_db:
        sub_deadline_hit = 0
        for i, a_id in enumerate(assignment_ids):
            should_submit = False
            if st["perf"] == "high":
                should_submit = True
            elif st["perf"] == "average":
                should_submit = (i % 2 == 0)  # every other assignment
            # low performers don't submit

            if should_submit:
                db.assignment_submissions.insert_one({
                    "assignment_id": a_id,
                    "student_id": st["_id"],
                    "submitted_at": datetime.utcnow() - timedelta(days=1),
                    "submission_content": f"Submission by {st['name']}",
                    "status": "Submitted",
                    "is_late": False,
                    "marks_obtained": 0.0,
                    "feedback": ""
                })

    # ── TIMETABLE ─────────────────────────────────────────────────────────────────
    print("Seeding Timetable...")
    timetable_entries = [
        {"day": "Monday",    "time_slot": "09:00 - 10:00", "subject_id": subject_ids["CS301"], "faculty_id": f101_id, "room": "Room 301", "section": "A"},
        {"day": "Monday",    "time_slot": "10:00 - 11:00", "subject_id": subject_ids["CS302"], "faculty_id": f101_id, "room": "Room 302", "section": "A"},
        {"day": "Tuesday",   "time_slot": "09:00 - 10:00", "subject_id": subject_ids["IT301"], "faculty_id": f102_id, "room": "Room 401", "section": "A"},
        {"day": "Tuesday",   "time_slot": "10:00 - 11:00", "subject_id": subject_ids["IT302"], "faculty_id": f102_id, "room": "Room 402", "section": "A"},
        {"day": "Wednesday", "time_slot": "09:00 - 10:00", "subject_id": subject_ids["CS303"], "faculty_id": f101_id, "room": "Room 301", "section": "A"},
        {"day": "Thursday",  "time_slot": "09:00 - 10:00", "subject_id": subject_ids["EC301"], "faculty_id": faculty_ids["F103"], "room": "Room 501", "section": "B"},
        {"day": "Friday",    "time_slot": "11:00 - 12:00", "subject_id": subject_ids["CS301"], "faculty_id": f101_id, "room": "Room 301", "section": "B"},
    ]
    for e in timetable_entries:
        db.timetable.insert_one(e)

    # ── NOTICES ───────────────────────────────────────────────────────────────────
    print("Seeding Notices...")
    admin_user = db.users.find_one({"role": "admin"})
    admin_id = str(admin_user['_id'])
    notices_data = [
        {"title": "Mid-Semester Exam Schedule Released", "content": "The mid-semester examination schedule is now available. Please check with your department for exact room allocations.", "priority": "High",   "target_audience": "all"},
        {"title": "Campus Wi-Fi Maintenance",            "content": "Campus Wi-Fi will be down on Saturday from 11:00 PM to 2:00 AM for scheduled maintenance.",                           "priority": "Medium", "target_audience": "all"},
        {"title": "Faculty Development Workshop",        "content": "A faculty development workshop on modern teaching methodologies will be held this Friday at 3 PM in Room 201.",       "priority": "Medium", "target_audience": "faculty"},
        {"title": "Sports Day Registration Open",        "content": "Registrations are now open for Annual Sports Day. Contact your class representative to register before Friday.",      "priority": "Low",    "target_audience": "student"},
    ]
    for n in notices_data:
        db.notices.insert_one({**n, "date": today.strftime('%Y-%m-%d'), "created_by": admin_id})

    # ── NOTIFICATIONS ─────────────────────────────────────────────────────────────
    print("Seeding Notifications...")
    for st in students_in_db:
        db.notifications.insert_one({
            "user_id": st["user_id"],
            "title": "Welcome to Smart Campus! 🎓",
            "content": "Your student account is now active. Explore your attendance, marks, and assignments from your dashboard.",
            "timestamp": datetime.utcnow(),
            "is_read": False
        })
        if st["perf"] == "low":
            db.notifications.insert_one({
                "user_id": st["user_id"],
                "title": "Attendance Alert ⚠️",
                "content": "Your overall attendance is below 75%. Please attend lectures regularly to avoid academic penalties.",
                "timestamp": datetime.utcnow() - timedelta(hours=2),
                "is_read": False
            })

    print("\n" + "="*60)
    print("  Database Seeding Completed Successfully!")
    print("  Seeded:")
    print("  - 1 Admin  | 3 Faculty  | 10 Students")
    print("  - 3 Departments  | 6 Subjects")
    print("  - 24 days Attendance per student/subject")
    print("  - Midterm & Quiz Marks for all students")
    print("  - 3 Assignments (1 overdue, 1 upcoming, 1 future)")
    print("  - 7 Timetable Entries with conflict-free slots")
    print("  - 4 Notices  | Welcome + Alert Notifications")
    print("="*60)
    print("\n  Demo Accounts:")
    print("  Admin   : admin@smartcampus.com   / Admin@123")
    print("  Faculty : faculty@smartcampus.com / Faculty@123")
    print("  Student : student@smartcampus.com / Student@123")
    print("="*60 + "\n")

if __name__ == '__main__':
    seed_db()
