from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId
from datetime import datetime

marks_bp = Blueprint('marks', __name__)

@marks_bp.route('', methods=['GET'])
@token_required
def get_marks():
    try:
        db = get_db()
        
        if g.role == 'student':
            student = db.students.find_one({"user_id": g.user_id})
            if not student:
                return jsonify({"error": "Student profile not found."}), 404
            
            student_id_str = str(student['_id'])
            marks_records = list(db.marks.find({"student_id": student_id_str}))
            
            result = []
            for m in marks_records:
                sub = db.subjects.find_one({"_id": ObjectId(m['subject_id'])})
                pct = (m['marks_obtained'] / m['max_marks'] * 100) if m['max_marks'] > 0 else 0
                result.append({
                    "id": str(m['_id']),
                    "subject_id": m['subject_id'],
                    "subject_name": sub['name'] if sub else "Unknown",
                    "subject_code": sub['code'] if sub else "",
                    "exam_type": m['exam_type'],
                    "marks_obtained": m['marks_obtained'],
                    "max_marks": m['max_marks'],
                    "percentage": round(pct, 2)
                })
            return jsonify(result), 200
            
        else:
            subject_id = request.args.get('subject_id')
            exam_type = request.args.get('exam_type')
            section = request.args.get('section')
            semester = request.args.get('semester')
            
            if not subject_id or not exam_type:
                return jsonify({"error": "Parameters 'subject_id' and 'exam_type' are required."}), 400
                
            subject = db.subjects.find_one({"_id": ObjectId(subject_id)})
            if not subject:
                return jsonify({"error": "Subject not found."}), 404
                
            query = {"department_id": subject['department_id']}
            if section:
                query['section'] = section
            if semester:
                query['semester'] = int(semester)
                
            students = list(db.students.find(query))
            marked_records = list(db.marks.find({
                "subject_id": subject_id,
                "exam_type": exam_type
            }))
            
            marked_map = {r['student_id']: (r['marks_obtained'], r['max_marks']) for r in marked_records}
            
            result = []
            for s in students:
                student_id_str = str(s['_id'])
                scores = marked_map.get(student_id_str, (None, None))
                result.append({
                    "student_id": student_id_str,
                    "student_number": s.get('student_id'),
                    "name": s.get('name'),
                    "semester": s.get('semester'),
                    "section": s.get('section'),
                    "marks_obtained": scores[0],
                    "max_marks": scores[1]
                })
                
            return jsonify(result), 200
            
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@marks_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin', 'faculty')
def enter_marks():
    data = request.get_json()
    if not data or not data.get('subject_id') or not data.get('exam_type') or not data.get('records'):
        return jsonify({"error": "Parameters 'subject_id', 'exam_type', and 'records' are required."}), 400
        
    subject_id = data.get('subject_id')
    exam_type = data.get('exam_type')
    records = data.get('records')
    
    try:
        db = get_db()
        subject = db.subjects.find_one({"_id": ObjectId(subject_id)})
        sub_name = subject['name'] if subject else "Subject"
        
        saved_count = 0
        for r in records:
            student_id = r.get('student_id')
            marks_obtained = r.get('marks_obtained')
            max_marks = r.get('max_marks')
            
            if not student_id or marks_obtained is None or not max_marks:
                continue
                
            db.marks.update_one(
                {
                    "student_id": student_id,
                    "subject_id": subject_id,
                    "exam_type": exam_type
                },
                {
                    "$set": {
                        "marks_obtained": float(marks_obtained),
                        "max_marks": float(max_marks)
                    }
                },
                upsert=True
            )
            saved_count += 1
            
            # --- FULL PROJECT NOTIFICATION LOGIC ---
            # If student performs poorly (below 50%), create a notification
            pct = (float(marks_obtained) / float(max_marks) * 100)
            if pct < 50.0:
                student_doc = db.students.find_one({"_id": ObjectId(student_id)})
                if student_doc:
                    db.notifications.insert_one({
                        "user_id": student_doc['user_id'],
                        "title": "Academic Performance Alert 📊",
                        "content": f"You scored {marks_obtained}/{max_marks} ({round(pct, 1)}%) in your {exam_type} for '{sub_name}'. Standard performance suggests seeking faculty support.",
                        "timestamp": datetime.utcnow(),
                        "is_read": False
                    })
            
        return jsonify({"message": f"Marks recorded for {saved_count} students."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
