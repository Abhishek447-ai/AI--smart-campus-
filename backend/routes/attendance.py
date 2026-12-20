from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId
from datetime import datetime

attendance_bp = Blueprint('attendance', __name__)

@attendance_bp.route('', methods=['GET'])
@token_required
def get_attendance():
    try:
        db = get_db()
        
        if g.role == 'student':
            student = db.students.find_one({"user_id": g.user_id})
            if not student:
                return jsonify({"error": "Student profile not found."}), 404
            
            student_id_str = str(student['_id'])
            records = list(db.attendance.find({"student_id": student_id_str}))
            
            subject_stats = {}
            for r in records:
                sub_id = r['subject_id']
                if sub_id not in subject_stats:
                    sub = db.subjects.find_one({"_id": ObjectId(sub_id)})
                    subject_stats[sub_id] = {
                        "subject_name": sub['name'] if sub else "Unknown",
                        "subject_code": sub['code'] if sub else "",
                        "present": 0,
                        "absent": 0,
                        "total": 0
                    }
                
                subject_stats[sub_id]['total'] += 1
                if r['status'] == 'Present':
                    subject_stats[sub_id]['present'] += 1
                else:
                    subject_stats[sub_id]['absent'] += 1
            
            summary = []
            for sub_id, stats in subject_stats.items():
                percentage = (stats['present'] / stats['total'] * 100) if stats['total'] > 0 else 0
                summary.append({
                    "subject_id": sub_id,
                    "subject_name": stats['subject_name'],
                    "subject_code": stats['subject_code'],
                    "present": stats['present'],
                    "absent": stats['absent'],
                    "total": stats['total'],
                    "percentage": round(percentage, 2)
                })
                
            formatted_records = []
            for r in records:
                sub = db.subjects.find_one({"_id": ObjectId(r['subject_id'])})
                formatted_records.append({
                    "id": str(r['_id']),
                    "date": r['date'],
                    "status": r['status'],
                    "subject_name": sub['name'] if sub else "Unknown",
                    "subject_code": sub['code'] if sub else ""
                })
                
            formatted_records.sort(key=lambda x: x['date'], reverse=True)
            
            return jsonify({
                "summary": summary,
                "records": formatted_records
            }), 200
            
        else:
            subject_id = request.args.get('subject_id')
            date = request.args.get('date')
            section = request.args.get('section')
            semester = request.args.get('semester')
            
            if not subject_id or not date:
                return jsonify({"error": "Parameters 'subject_id' and 'date' are required."}), 400
                
            subject = db.subjects.find_one({"_id": ObjectId(subject_id)})
            if not subject:
                return jsonify({"error": "Subject not found."}), 404
                
            query = {"department_id": subject['department_id']}
            if section:
                query['section'] = section
            if semester:
                query['semester'] = int(semester)
                
            students = list(db.students.find(query))
            marked_records = list(db.attendance.find({
                "subject_id": subject_id,
                "date": date
            }))
            
            marked_map = {r['student_id']: r['status'] for r in marked_records}
            
            result = []
            for s in students:
                student_id_str = str(s['_id'])
                result.append({
                    "student_id": student_id_str,
                    "student_number": s.get('student_id'),
                    "name": s.get('name'),
                    "semester": s.get('semester'),
                    "section": s.get('section'),
                    "status": marked_map.get(student_id_str, None)
                })
                
            return jsonify(result), 200
            
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@attendance_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin', 'faculty')
def mark_attendance():
    data = request.get_json()
    if not data or not data.get('subject_id') or not data.get('date') or not data.get('records'):
        return jsonify({"error": "Parameters 'subject_id', 'date', and 'records' are required."}), 400
        
    subject_id = data.get('subject_id')
    date = data.get('date')
    records = data.get('records')
    
    try:
        db = get_db()
        subject = db.subjects.find_one({"_id": ObjectId(subject_id)})
        sub_name = subject['name'] if subject else "Class"
        
        saved_count = 0
        for r in records:
            student_id = r.get('student_id')
            status = r.get('status')
            if not student_id or status not in ['Present', 'Absent']:
                continue
                
            db.attendance.update_one(
                {
                    "student_id": student_id,
                    "subject_id": subject_id,
                    "date": date
                },
                {
                    "$set": {
                        "status": status
                    }
                },
                upsert=True
            )
            saved_count += 1
            
            # --- FULL PROJECT NOTIFICATION LOGIC ---
            # If student is absent, create a custom warning notification!
            if status == 'Absent':
                student_doc = db.students.find_one({"_id": ObjectId(student_id)})
                if student_doc:
                    # Let's count student's presence percentage to trigger custom alert if below 75%
                    s_total = db.attendance.count_documents({"student_id": student_id, "subject_id": subject_id})
                    s_present = db.attendance.count_documents({"student_id": student_id, "subject_id": subject_id, "status": "Present"})
                    pct = (s_present / s_total * 100) if s_total > 0 else 0
                    
                    if pct < 75.0 and s_total >= 3: # warn if they are falling behind
                        db.notifications.insert_one({
                            "user_id": student_doc['user_id'],
                            "title": "Attendance Alert Warning ⚠️",
                            "content": f"Your attendance in '{sub_name}' has fallen to {round(pct, 1)}%, which is below the required 75% threshold. Please attend upcoming lectures.",
                            "timestamp": datetime.utcnow(),
                            "is_read": False
                        })
            
        return jsonify({"message": f"Attendance marked for {saved_count} students."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
