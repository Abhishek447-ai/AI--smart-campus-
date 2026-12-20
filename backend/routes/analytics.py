from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId
from datetime import datetime

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/dashboard', methods=['GET'])
@token_required
@roles_allowed('admin')
def get_analytics_dashboard():
    try:
        db = get_db()

        # --- CORE KPIs ---
        total_students = db.students.count_documents({})
        total_faculty = db.faculty.count_documents({})
        total_att = db.attendance.count_documents({})
        present_att = db.attendance.count_documents({"status": "Present"})
        avg_attendance = round((present_att / total_att * 100), 1) if total_att > 0 else 0.0

        # Average marks across all students
        all_marks = list(db.marks.find({"exam_type": "Midterm"}))
        if all_marks:
            total_obtained = sum(m['marks_obtained'] for m in all_marks)
            total_max = sum(m['max_marks'] for m in all_marks)
            avg_marks = round((total_obtained / total_max * 100), 1) if total_max > 0 else 0.0
        else:
            avg_marks = 0.0

        # At-risk students: attendance < 75% OR avg marks < 50%
        all_students = list(db.students.find())
        at_risk_count = 0
        for s in all_students:
            s_id = str(s['_id'])
            s_total = db.attendance.count_documents({"student_id": s_id})
            s_present = db.attendance.count_documents({"student_id": s_id, "status": "Present"})
            att_pct = (s_present / s_total * 100) if s_total > 0 else 100

            s_marks = list(db.marks.find({"student_id": s_id, "exam_type": "Midterm"}))
            if s_marks:
                s_obtained = sum(m['marks_obtained'] for m in s_marks)
                s_max = sum(m['max_marks'] for m in s_marks)
                marks_pct = (s_obtained / s_max * 100) if s_max > 0 else 100
            else:
                marks_pct = 100

            if att_pct < 75 or marks_pct < 50:
                at_risk_count += 1

        # Pending assignments
        pending_assignments = db.assignments.count_documents({})  # total assignments created
        total_submissions = db.assignment_submissions.count_documents({})
        pending_count = max(0, (pending_assignments * max(1, total_students)) - total_submissions)

        # --- CHART DATA ---
        # 1. Department performance (avg marks)
        dept_perf = []
        depts = list(db.departments.find())
        for d in depts:
            dept_students = list(db.students.find({"department_id": str(d['_id'])}))
            dept_student_ids = [str(s['_id']) for s in dept_students]
            dept_marks = list(db.marks.find({"student_id": {"$in": dept_student_ids}, "exam_type": "Midterm"}))
            if dept_marks:
                d_obtained = sum(m['marks_obtained'] for m in dept_marks)
                d_max = sum(m['max_marks'] for m in dept_marks)
                d_avg = round((d_obtained / d_max * 100), 1) if d_max > 0 else 0
            else:
                d_avg = 0
            dept_perf.append({"department": d['code'], "avg_marks": d_avg})

        # 2. Marks distribution (grade buckets)
        grade_dist = {"A (90-100)": 0, "B (75-89)": 0, "C (60-74)": 0, "D (50-59)": 0, "F (<50)": 0}
        for s in all_students:
            s_id = str(s['_id'])
            s_marks = list(db.marks.find({"student_id": s_id, "exam_type": "Midterm"}))
            if s_marks:
                total_obt = sum(m['marks_obtained'] for m in s_marks)
                total_mx = sum(m['max_marks'] for m in s_marks)
                pct = (total_obt / total_mx * 100) if total_mx > 0 else 0
                if pct >= 90: grade_dist["A (90-100)"] += 1
                elif pct >= 75: grade_dist["B (75-89)"] += 1
                elif pct >= 60: grade_dist["C (60-74)"] += 1
                elif pct >= 50: grade_dist["D (50-59)"] += 1
                else: grade_dist["F (<50)"] += 1

        # 3. Subject attendance trend
        subjects = list(db.subjects.find().limit(5))
        subject_att_trend = []
        for sub in subjects:
            sub_id = str(sub['_id'])
            sub_total = db.attendance.count_documents({"subject_id": sub_id})
            sub_present = db.attendance.count_documents({"subject_id": sub_id, "status": "Present"})
            rate = round((sub_present / sub_total * 100), 1) if sub_total > 0 else 0
            subject_att_trend.append({"subject": sub['code'], "rate": rate})

        # 4. Risk distribution
        risk_dist = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
        for s in all_students:
            s_id = str(s['_id'])
            s_total = db.attendance.count_documents({"student_id": s_id})
            s_present = db.attendance.count_documents({"student_id": s_id, "status": "Present"})
            att_pct = (s_present / s_total * 100) if s_total > 0 else 100

            s_marks_list = list(db.marks.find({"student_id": s_id, "exam_type": "Midterm"}))
            if s_marks_list:
                s_obt = sum(m['marks_obtained'] for m in s_marks_list)
                s_mx = sum(m['max_marks'] for m in s_marks_list)
                marks_pct = (s_obt / s_mx * 100) if s_mx > 0 else 100
            else:
                marks_pct = 100

            risk_score = 0
            if att_pct < 60: risk_score += 40
            elif att_pct < 75: risk_score += 25
            if marks_pct < 40: risk_score += 40
            elif marks_pct < 60: risk_score += 25

            if risk_score >= 50: risk_dist["HIGH"] += 1
            elif risk_score >= 25: risk_dist["MEDIUM"] += 1
            else: risk_dist["LOW"] += 1

        return jsonify({
            "kpis": {
                "students": total_students,
                "faculty": total_faculty,
                "avg_attendance": avg_attendance,
                "avg_marks": avg_marks,
                "at_risk": at_risk_count,
                "pending_assignments": pending_count
            },
            "charts": {
                "department_performance": dept_perf,
                "marks_distribution": grade_dist,
                "subject_attendance_trend": subject_att_trend,
                "risk_distribution": risk_dist
            }
        }), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@analytics_bp.route('/at-risk-students', methods=['GET'])
@token_required
@roles_allowed('admin', 'faculty')
def get_at_risk_students():
    try:
        db = get_db()
        all_students = list(db.students.find())
        at_risk = []

        for s in all_students:
            s_id = str(s['_id'])
            s_total = db.attendance.count_documents({"student_id": s_id})
            s_present = db.attendance.count_documents({"student_id": s_id, "status": "Present"})
            att_pct = round((s_present / s_total * 100), 1) if s_total > 0 else 0

            s_marks_list = list(db.marks.find({"student_id": s_id, "exam_type": "Midterm"}))
            if s_marks_list:
                s_obt = sum(m['marks_obtained'] for m in s_marks_list)
                s_mx = sum(m['max_marks'] for m in s_marks_list)
                marks_pct = round((s_obt / s_mx * 100), 1) if s_mx > 0 else 0
            else:
                marks_pct = 0

            dept = db.departments.find_one({"_id": ObjectId(s['department_id'])}) if s.get('department_id') else None

            risk_score = 0
            reasons = []
            if att_pct < 60:
                risk_score += 40
                reasons.append(f"Very low attendance ({att_pct}%)")
            elif att_pct < 75:
                risk_score += 25
                reasons.append(f"Below required attendance ({att_pct}%)")
            if marks_pct < 40:
                risk_score += 40
                reasons.append(f"Very low midterm scores ({marks_pct}%)")
            elif marks_pct < 60:
                risk_score += 25
                reasons.append(f"Below average midterm scores ({marks_pct}%)")

            if risk_score >= 25:
                level = "HIGH" if risk_score >= 50 else "MEDIUM"
                at_risk.append({
                    "student_id": s.get('student_id'),
                    "name": s.get('name'),
                    "department": dept['name'] if dept else "Unknown",
                    "attendance_pct": att_pct,
                    "marks_pct": marks_pct,
                    "risk_level": level,
                    "risk_score": risk_score,
                    "reasons": reasons
                })

        # Sort by risk score descending
        at_risk.sort(key=lambda x: x['risk_score'], reverse=True)
        return jsonify(at_risk), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
