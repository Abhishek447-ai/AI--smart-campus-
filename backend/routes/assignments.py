from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId
from datetime import datetime

assignments_bp = Blueprint('assignments', __name__)

@assignments_bp.route('', methods=['GET'])
@token_required
def get_assignments():
    try:
        db = get_db()
        
        if g.role == 'student':
            student = db.students.find_one({"user_id": g.user_id})
            if not student:
                return jsonify({"error": "Student profile not found."}), 404
                
            # Find assignments for subjects in student's department
            # (In this simple schema, students are in a department. We find all subjects in that department)
            subjects = list(db.subjects.find({"department_id": student['department_id']}))
            subject_ids = [str(s['_id']) for s in subjects]
            
            assignments = list(db.assignments.find({"subject_id": {"$in": subject_ids}}))
            
            result = []
            for a in assignments:
                sub = db.subjects.find_one({"_id": ObjectId(a['subject_id'])})
                # Check if this student submitted
                submission = db.assignment_submissions.find_one({
                    "assignment_id": str(a['_id']),
                    "student_id": str(student['_id'])
                })
                
                status = "Pending"
                marks_obtained = None
                feedback = None
                
                if submission:
                    status = submission['status']
                    marks_obtained = submission.get('marks_obtained')
                    feedback = submission.get('feedback')
                    
                # Deadline check
                is_overdue = False
                if status == "Pending":
                    deadline_date = datetime.strptime(a['deadline'], '%Y-%m-%d').date()
                    if deadline_date < datetime.utcnow().date():
                        is_overdue = True
                        status = "Overdue"
                
                result.append({
                    "id": str(a['_id']),
                    "title": a['title'],
                    "description": a['description'],
                    "deadline": a['deadline'],
                    "max_marks": a['max_marks'],
                    "subject_name": sub['name'] if sub else "Unknown",
                    "subject_code": sub['code'] if sub else "",
                    "status": status,
                    "is_overdue": is_overdue,
                    "marks_obtained": marks_obtained,
                    "feedback": feedback
                })
            return jsonify(result), 200
            
        elif g.role == 'faculty':
            faculty = db.faculty.find_one({"user_id": g.user_id})
            if not faculty:
                return jsonify({"error": "Faculty profile not found."}), 404
                
            assignments = list(db.assignments.find({"faculty_id": str(faculty['_id'])}))
            result = []
            for a in assignments:
                sub = db.subjects.find_one({"_id": ObjectId(a['subject_id'])})
                sub_count = db.assignment_submissions.count_documents({"assignment_id": str(a['_id'])})
                result.append({
                    "id": str(a['_id']),
                    "title": a['title'],
                    "description": a['description'],
                    "deadline": a['deadline'],
                    "max_marks": a['max_marks'],
                    "subject_name": sub['name'] if sub else "Unknown",
                    "subject_code": sub['code'] if sub else "",
                    "submission_count": sub_count
                })
            return jsonify(result), 200
            
        else: # Admin sees all
            assignments = list(db.assignments.find())
            result = []
            for a in assignments:
                sub = db.subjects.find_one({"_id": ObjectId(a['subject_id'])})
                fac = db.faculty.find_one({"_id": ObjectId(a['faculty_id'])})
                result.append({
                    "id": str(a['_id']),
                    "title": a['title'],
                    "description": a['description'],
                    "deadline": a['deadline'],
                    "max_marks": a['max_marks'],
                    "subject_name": sub['name'] if sub else "Unknown",
                    "subject_code": sub['code'] if sub else "",
                    "faculty_name": fac['name'] if fac else "Unknown"
                })
            return jsonify(result), 200
            
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@assignments_bp.route('', methods=['POST'])
@token_required
@roles_allowed('faculty', 'admin')
def create_assignment():
    data = request.get_json()
    required = ['subject_id', 'title', 'description', 'deadline', 'max_marks']
    for r in required:
        if not data.get(r):
            return jsonify({"error": f"Field '{r}' is required."}), 400
            
    subject_id = data.get('subject_id')
    title = data.get('title').strip()
    description = data.get('description').strip()
    deadline = data.get('deadline') # YYYY-MM-DD
    max_marks = float(data.get('max_marks'))
    
    try:
        db = get_db()
        
        # Get faculty ID
        if g.role == 'faculty':
            faculty = db.faculty.find_one({"user_id": g.user_id})
            faculty_id_str = str(faculty['_id'])
        else:
            # Admin needs a faculty associated, fallback to first faculty or None
            fac = db.faculty.find_one({})
            faculty_id_str = str(fac['_id']) if fac else "admin"
            
        # Verify subject
        subject = db.subjects.find_one({"_id": ObjectId(subject_id)})
        if not subject:
            return jsonify({"error": "Subject not found."}), 404
            
        assignment_doc = {
            "subject_id": subject_id,
            "faculty_id": faculty_id_str,
            "title": title,
            "description": description,
            "deadline": deadline,
            "max_marks": max_marks
        }
        
        result = db.assignments.insert_one(assignment_doc)
        a_id = str(result.inserted_id)
        
        # Notify students in this department
        students = list(db.students.find({"department_id": subject['department_id']}))
        for s in students:
            db.notifications.insert_one({
                "user_id": s['user_id'],
                "title": "New Assignment Published 📝",
                "content": f"New assignment '{title}' published for '{subject['name']}'. Deadline: {deadline}.",
                "timestamp": datetime.utcnow(),
                "is_read": False
            })
            
        return jsonify({
            "message": "Assignment created and students notified.",
            "id": a_id
        }), 201
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@assignments_bp.route('/<id>/submit', methods=['POST'])
@token_required
@roles_allowed('student')
def submit_assignment(id):
    data = request.get_json()
    if not data or not data.get('submission_content'):
        return jsonify({"error": "Submission content is required."}), 400
        
    content = data.get('submission_content').strip()
    
    try:
        db = get_db()
        student = db.students.find_one({"user_id": g.user_id})
        if not student:
            return jsonify({"error": "Student profile not found."}), 404
            
        # Check if assignment exists
        assignment = db.assignments.find_one({"_id": ObjectId(id)})
        if not assignment:
            return jsonify({"error": "Assignment not found."}), 404
            
        # Verify deadline has not passed (soft check - block if strictly necessary, otherwise accept but mark late)
        deadline_date = datetime.strptime(assignment['deadline'], '%Y-%m-%d').date()
        is_late = deadline_date < datetime.utcnow().date()
        
        submission_doc = {
            "assignment_id": id,
            "student_id": str(student['_id']),
            "submitted_at": datetime.utcnow(),
            "submission_content": content,
            "status": "Submitted",
            "is_late": is_late,
            "marks_obtained": 0.0,
            "feedback": ""
        }
        
        db.assignment_submissions.update_one(
            {
                "assignment_id": id,
                "student_id": str(student['_id'])
            },
            {
                "$set": submission_doc
            },
            upsert=True
        )
        
        return jsonify({"message": "Assignment submitted successfully."}), 200
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@assignments_bp.route('/submissions/<assignment_id>', methods=['GET'])
@token_required
@roles_allowed('faculty', 'admin')
def get_assignment_submissions(assignment_id):
    try:
        db = get_db()
        submissions = list(db.assignment_submissions.find({"assignment_id": assignment_id}))
        result = []
        for s in submissions:
            student = db.students.find_one({"_id": ObjectId(s['student_id'])})
            result.append({
                "id": str(s['_id']),
                "student_name": student['name'] if student else "Unknown",
                "student_number": student['student_id'] if student else "",
                "submitted_at": s['submitted_at'].strftime('%Y-%m-%d %H:%M'),
                "submission_content": s['submission_content'],
                "status": s['status'],
                "is_late": s.get('is_late', False),
                "marks_obtained": s.get('marks_obtained', 0.0),
                "feedback": s.get('feedback', '')
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@assignments_bp.route('/submissions/<submission_id>/grade', methods=['POST'])
@token_required
@roles_allowed('faculty', 'admin')
def grade_submission(submission_id):
    data = request.get_json()
    if not data or data.get('marks_obtained') is None:
        return jsonify({"error": "Marks obtained are required."}), 400
        
    marks = float(data.get('marks_obtained'))
    feedback = data.get('feedback', '').strip()
    
    try:
        db = get_db()
        sub = db.assignment_submissions.find_one({"_id": ObjectId(submission_id)})
        if not sub:
            return jsonify({"error": "Submission not found."}), 404
            
        assignment = db.assignments.find_one({"_id": ObjectId(sub['assignment_id'])})
        if not assignment:
            return jsonify({"error": "Associated assignment not found."}), 404
            
        if marks > assignment['max_marks']:
            return jsonify({"error": f"Marks cannot exceed assignment maximum of {assignment['max_marks']}."}), 400
            
        db.assignment_submissions.update_one(
            {"_id": ObjectId(submission_id)},
            {
                "$set": {
                    "marks_obtained": marks,
                    "feedback": feedback,
                    "status": "Graded"
                }
            }
        )
        
        # Notify student
        student = db.students.find_one({"_id": ObjectId(sub['student_id'])})
        if student:
            db.notifications.insert_one({
                "user_id": student['user_id'],
                "title": "Assignment Graded 🎓",
                "content": f"Your submission for '{assignment['title']}' has been graded. Marks: {marks}/{assignment['max_marks']}.",
                "timestamp": datetime.utcnow(),
                "is_read": False
            })
            
        return jsonify({"message": "Submission graded successfully."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
