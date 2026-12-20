import re
from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import check_password, generate_token, token_required, roles_allowed
from bson import ObjectId

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({"error": "Email and password are required."}), 400
        
    email = data.get('email').strip().lower()
    password = data.get('password')
    
    try:
        db = get_db()
        user = db.users.find_one({"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}})
        if not user:
            return jsonify({"error": "Invalid email or password."}), 401
            
        if not check_password(password, user['password']):
            return jsonify({"error": "Invalid email or password."}), 401
            
        user_id_str = str(user['_id'])
        token = generate_token(user_id_str, user['email'], user['role'])
        
        name = user.get('name', 'User')
        profile_details = {}
        
        if user['role'] == 'student':
            student = db.students.find_one({"user_id": user_id_str})
            if student:
                name = student.get('name', name)
                profile_details = {
                    "student_id": student.get('student_id'),
                    "department_id": student.get('department_id'),
                    "course": student.get('course'),
                    "semester": student.get('semester'),
                    "section": student.get('section'),
                    "phone": student.get('phone')
                }
        elif user['role'] == 'faculty':
            faculty = db.faculty.find_one({"user_id": user_id_str})
            if faculty:
                name = faculty.get('name', name)
                profile_details = {
                    "faculty_id": faculty.get('faculty_id'),
                    "department_id": faculty.get('department_id'),
                    "phone": faculty.get('phone'),
                    "assigned_subjects": [str(s) for s in faculty.get('assigned_subjects', [])]
                }
                
        return jsonify({
            "message": "Login successful",
            "token": token,
            "user": {
                "id": user_id_str,
                "email": user['email'],
                "role": user['role'],
                "name": name,
                **profile_details
            }
        }), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@auth_bp.route('/profile', methods=['GET'])
@token_required
def get_profile():
    try:
        db = get_db()
        user = db.users.find_one({"_id": ObjectId(g.user_id)})
        if not user:
            return jsonify({"error": "User not found."}), 404
            
        name = user.get('name', 'User')
        profile_details = {}
        
        if g.role == 'student':
            student = db.students.find_one({"user_id": g.user_id})
            if student:
                name = student.get('name', name)
                profile_details = {
                    "student_id": student.get('student_id'),
                    "department_id": student.get('department_id'),
                    "course": student.get('course'),
                    "semester": student.get('semester'),
                    "section": student.get('section'),
                    "phone": student.get('phone')
                }
        elif g.role == 'faculty':
            faculty = db.faculty.find_one({"user_id": g.user_id})
            if faculty:
                name = faculty.get('name', name)
                profile_details = {
                    "faculty_id": faculty.get('faculty_id'),
                    "department_id": faculty.get('department_id'),
                    "phone": faculty.get('phone'),
                    "assigned_subjects": [str(s) for s in faculty.get('assigned_subjects', [])]
                }
                
        return jsonify({
            "id": g.user_id,
            "email": g.email,
            "role": g.role,
            "name": name,
            **profile_details
        }), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@auth_bp.route('/admin-stats', methods=['GET'])
@token_required
@roles_allowed('admin')
def get_admin_stats():
    try:
        db = get_db()
        
        total_students = db.students.count_documents({})
        total_faculty = db.faculty.count_documents({})
        total_departments = db.departments.count_documents({})
        total_subjects = db.subjects.count_documents({})
        
        total_att = db.attendance.count_documents({})
        present_att = db.attendance.count_documents({"status": "Present"})
        avg_attendance = round((present_att / total_att * 100), 1) if total_att > 0 else 0.0
        
        dept_dist = []
        depts = list(db.departments.find())
        for d in depts:
            count = db.students.count_documents({"department_id": str(d['_id'])})
            dept_dist.append({
                "department_name": d['name'],
                "department_code": d['code'],
                "student_count": count
            })
            
        sub_att = []
        subjects = list(db.subjects.find().limit(5))
        for s in subjects:
            s_id = str(s['_id'])
            s_total = db.attendance.count_documents({"subject_id": s_id})
            s_present = db.attendance.count_documents({"subject_id": s_id, "status": "Present"})
            rate = round((s_present / s_total * 100), 1) if s_total > 0 else 0.0
            sub_att.append({
                "subject_name": s['name'],
                "subject_code": s['code'],
                "attendance_rate": rate
            })
            
        return jsonify({
            "kpis": {
                "students": total_students,
                "faculty": total_faculty,
                "departments": total_departments,
                "subjects": total_subjects,
                "avg_attendance": avg_attendance
            },
            "department_distribution": dept_dist,
            "subject_attendance": sub_att
        }), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@auth_bp.route('/faculty-stats', methods=['GET'])
@token_required
@roles_allowed('faculty')
def get_faculty_stats():
    try:
        db = get_db()
        faculty = db.faculty.find_one({"user_id": g.user_id})
        if not faculty:
            return jsonify({"error": "Faculty profile not found."}), 404
            
        assigned_subs = faculty.get('assigned_subjects', [])
        student_count = db.students.count_documents({"department_id": faculty['department_id']})
        subject_count = len(assigned_subs)
        
        total_att = db.attendance.count_documents({"subject_id": {"$in": assigned_subs}})
        present_att = db.attendance.count_documents({"subject_id": {"$in": assigned_subs}, "status": "Present"})
        avg_attendance = round((present_att / total_att * 100), 1) if total_att > 0 else 0.0
        
        marks_list = list(db.marks.find({"subject_id": {"$in": assigned_subs}, "exam_type": "Midterm"}))
        if marks_list:
            total_obtained = sum(m['marks_obtained'] for m in marks_list)
            total_max = sum(m['max_marks'] for m in marks_list)
            avg_marks_pct = round((total_obtained / total_max * 100), 1) if total_max > 0 else 0.0
        else:
            avg_marks_pct = 0.0
            
        subject_summaries = []
        for sub_id in assigned_subs:
            sub = db.subjects.find_one({"_id": ObjectId(sub_id)})
            if not sub:
                continue
            s_total = db.attendance.count_documents({"subject_id": sub_id})
            s_present = db.attendance.count_documents({"subject_id": sub_id, "status": "Present"})
            s_att = round((s_present / s_total * 100), 1) if s_total > 0 else 0.0
            
            s_marks = list(db.marks.find({"subject_id": sub_id, "exam_type": "Midterm"}))
            if s_marks:
                s_obtained = sum(m['marks_obtained'] for m in s_marks)
                s_max = sum(m['max_marks'] for m in s_marks)
                s_avg_marks = round((s_obtained / s_max * 100), 1) if s_max > 0 else 0.0
            else:
                s_avg_marks = 0.0
                
            subject_summaries.append({
                "subject_name": sub['name'],
                "subject_code": sub['code'],
                "avg_attendance": s_att,
                "avg_marks": s_avg_marks
            })
            
        return jsonify({
            "kpis": {
                "assigned_students": student_count,
                "assigned_subjects": subject_count,
                "avg_attendance": avg_attendance,
                "avg_marks": avg_marks_pct
            },
            "subject_summaries": subject_summaries
        }), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
