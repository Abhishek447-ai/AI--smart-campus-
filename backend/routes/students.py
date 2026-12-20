from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed, hash_password
from bson import ObjectId

students_bp = Blueprint('students', __name__)

@students_bp.route('', methods=['GET'])
@token_required
@roles_allowed('admin', 'faculty')
def get_students():
    try:
        db = get_db()
        search = request.args.get('search', '').strip()
        dept_id = request.args.get('department_id', '').strip()
        
        query = {}
        if search:
            query['$or'] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"student_id": {"$regex": search, "$options": "i"}},
                {"email": {"$regex": search, "$options": "i"}}
            ]
        if dept_id:
            query['department_id'] = dept_id
            
        students = list(db.students.find(query))
        result = []
        for s in students:
            dept = db.departments.find_one({"_id": ObjectId(s['department_id'])}) if s.get('department_id') else None
            result.append({
                "id": str(s['_id']),
                "user_id": s.get('user_id'),
                "student_id": s.get('student_id'),
                "name": s.get('name'),
                "email": s.get('email'),
                "phone": s.get('phone'),
                "department_id": s.get('department_id'),
                "department_name": dept['name'] if dept else "Unknown",
                "course": s.get('course'),
                "semester": s.get('semester'),
                "section": s.get('section')
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@students_bp.route('/<id>', methods=['GET'])
@token_required
def get_student(id):
    try:
        db = get_db()
        student = db.students.find_one({"_id": ObjectId(id)})
        if not student:
            student = db.students.find_one({"user_id": id})
            
        if not student:
            return jsonify({"error": "Student not found."}), 404
            
        if g.role == 'student' and student.get('user_id') != g.user_id:
            return jsonify({"error": "Access denied."}), 403
            
        dept = db.departments.find_one({"_id": ObjectId(student['department_id'])}) if student.get('department_id') else None
        
        result = {
            "id": str(student['_id']),
            "user_id": student.get('user_id'),
            "student_id": student.get('student_id'),
            "name": student.get('name'),
            "email": student.get('email'),
            "phone": student.get('phone'),
            "department_id": student.get('department_id'),
            "department_name": dept['name'] if dept else "Unknown",
            "course": student.get('course'),
            "semester": student.get('semester'),
            "section": student.get('section')
        }
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@students_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin')
def create_student():
    data = request.get_json()
    required = ['student_id', 'name', 'email', 'phone', 'department_id', 'course', 'semester', 'section']
    for r in required:
        if not data.get(r):
            return jsonify({"error": f"Field '{r}' is required."}), 400
            
    student_id = data.get('student_id').strip().upper()
    email = data.get('email').strip().lower()
    name = data.get('name').strip()
    phone = data.get('phone').strip()
    department_id = data.get('department_id').strip()
    course = data.get('course').strip()
    semester = int(data.get('semester'))
    section = data.get('section').strip().upper()
    
    try:
        db = get_db()
        dept = db.departments.find_one({"_id": ObjectId(department_id)})
        if not dept:
            return jsonify({"error": "Department does not exist."}), 400
            
        if db.students.find_one({"student_id": student_id}):
            return jsonify({"error": f"Student ID {student_id} already exists."}), 400
        if db.users.find_one({"email": email}):
            return jsonify({"error": f"Email {email} is already registered."}), 400
            
        hashed = hash_password("Student@123")
        user_doc = {
            "email": email,
            "password": hashed,
            "role": "student",
            "name": name
        }
        user_result = db.users.insert_one(user_doc)
        user_id_str = str(user_result.inserted_id)
        
        student_doc = {
            "user_id": user_id_str,
            "student_id": student_id,
            "name": name,
            "email": email,
            "phone": phone,
            "department_id": department_id,
            "course": course,
            "semester": semester,
            "section": section
        }
        student_result = db.students.insert_one(student_doc)
        
        return jsonify({
            "message": "Student created successfully.",
            "id": str(student_result.inserted_id)
        }), 201
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@students_bp.route('/<id>', methods=['PUT'])
@token_required
@roles_allowed('admin')
def update_student(id):
    data = request.get_json()
    try:
        db = get_db()
        student = db.students.find_one({"_id": ObjectId(id)})
        if not student:
            return jsonify({"error": "Student not found."}), 404
            
        user_id = student.get('user_id')
        
        update_fields = {}
        for k in ['name', 'phone', 'department_id', 'course', 'semester', 'section']:
            if k in data:
                if k == 'semester':
                    update_fields[k] = int(data[k])
                else:
                    update_fields[k] = data[k]
                    
        if 'email' in data and data['email'].strip().lower() != student.get('email'):
            new_email = data['email'].strip().lower()
            if db.users.find_one({"email": new_email}):
                return jsonify({"error": f"Email {new_email} is already in use."}), 400
            update_fields['email'] = new_email
            db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"email": new_email}})
            
        if 'name' in data:
            db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"name": data['name']}})
            
        db.students.update_one({"_id": ObjectId(id)}, {"$set": update_fields})
        return jsonify({"message": "Student updated successfully."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@students_bp.route('/<id>', methods=['DELETE'])
@token_required
@roles_allowed('admin')
def delete_student(id):
    try:
        db = get_db()
        student = db.students.find_one({"_id": ObjectId(id)})
        if not student:
            return jsonify({"error": "Student not found."}), 404
            
        user_id = student.get('user_id')
        if user_id:
            db.users.delete_one({"_id": ObjectId(user_id)})
            
        db.students.delete_one({"_id": ObjectId(id)})
        db.attendance.delete_many({"student_id": id})
        db.marks.delete_many({"student_id": id})
        # Clean up assignments too (Full Project)
        db.assignment_submissions.delete_many({"student_id": id})
        db.notifications.delete_many({"user_id": user_id})
        
        return jsonify({"message": "Student profile deleted successfully."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
