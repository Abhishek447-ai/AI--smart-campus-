from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from services.ai_service import (
    call_gemini_json,
    get_api_key,
    fallback_risk_analysis,
    fallback_study_recommendation,
    fallback_question_generator,
)
from bson.objectid import ObjectId
from datetime import datetime

ai_bp = Blueprint('ai', __name__)

def get_student_context(db, student_id_str):
    """Gather all academic data for a student to pass to the AI."""
    student = db.students.find_one({"_id": ObjectId(student_id_str)})
    if not student:
        return None, None

    # Attendance per subject
    attendance_records = list(db.attendance.find({"student_id": student_id_str}))
    subject_att = {}
    for r in attendance_records:
        sub_id = r['subject_id']
        if sub_id not in subject_att:
            sub = db.subjects.find_one({"_id": ObjectId(sub_id)})
            subject_att[sub_id] = {
                "subject_name": sub['name'] if sub else "Unknown",
                "present": 0, "total": 0
            }
        subject_att[sub_id]['total'] += 1
        if r['status'] == 'Present':
            subject_att[sub_id]['present'] += 1

    attendance_summary = []
    overall_present = 0
    overall_total = 0
    for sub_id, data in subject_att.items():
        pct = round((data['present'] / data['total'] * 100), 1) if data['total'] > 0 else 0
        attendance_summary.append({
            "subject": data['subject_name'],
            "present": data['present'],
            "total": data['total'],
            "percentage": pct
        })
        overall_present += data['present']
        overall_total += data['total']
    overall_att_pct = round((overall_present / overall_total * 100), 1) if overall_total > 0 else 0

    # Marks per subject
    marks_records = list(db.marks.find({"student_id": student_id_str}))
    marks_summary = []
    total_obtained = 0
    total_max = 0
    for m in marks_records:
        sub = db.subjects.find_one({"_id": ObjectId(m['subject_id'])})
        pct = round((m['marks_obtained'] / m['max_marks'] * 100), 1) if m['max_marks'] > 0 else 0
        marks_summary.append({
            "subject": sub['name'] if sub else "Unknown",
            "exam_type": m['exam_type'],
            "obtained": m['marks_obtained'],
            "max": m['max_marks'],
            "percentage": pct
        })
        total_obtained += m['marks_obtained']
        total_max += m['max_marks']
    avg_marks_pct = round((total_obtained / total_max * 100), 1) if total_max > 0 else 0

    # Assignment completion
    dept_subjects = list(db.subjects.find({"department_id": student.get('department_id', '')}))
    dept_subject_ids = [str(s['_id']) for s in dept_subjects]
    total_assignments = db.assignments.count_documents({"subject_id": {"$in": dept_subject_ids}})
    completed_assignments = db.assignment_submissions.count_documents({
        "student_id": student_id_str,
        "status": {"$in": ["Submitted", "Graded"]}
    })
    assignment_completion_pct = round((completed_assignments / total_assignments * 100), 1) if total_assignments > 0 else 100

    context = {
        "student_name": student.get('name'),
        "overall_attendance": overall_att_pct,
        "avg_marks": avg_marks_pct,
        "assignment_completion": assignment_completion_pct,
        "attendance_by_subject": attendance_summary,
        "marks_by_subject": marks_summary,
        "total_assignments": total_assignments,
        "completed_assignments": completed_assignments
    }
    return student, context


@ai_bp.route('/risk-analysis', methods=['POST'])
@token_required
@roles_allowed('admin', 'faculty', 'student')
def risk_analysis():
    data = request.get_json()
    student_id = data.get('student_id')

    if not student_id:
        return jsonify({"error": "student_id is required."}), 400

    try:
        db = get_db()

        # Students can only analyze themselves
        if g.role == 'student':
            own_student = db.students.find_one({"user_id": g.user_id})
            if not own_student or student_id not in (str(own_student['_id']), g.user_id):
                return jsonify({"error": "Students can only analyze their own profile."}), 403
            student_id = str(own_student['_id'])

        student, context = get_student_context(db, student_id)
        if not student:
            return jsonify({"error": "Student not found."}), 404

        if context['total_assignments'] == 0 and not context['attendance_by_subject']:
            return jsonify({
                "error": "Insufficient academic data for reliable analysis.",
                "disclaimer": "This is an AI-assisted academic indicator. Please review with authorized faculty."
            }), 422

        prompt = f"""
You are an academic performance analyst. Analyze the following student academic data and provide a risk assessment.

Student: {context['student_name']}
Overall Attendance: {context['overall_attendance']}%
Average Midterm Marks: {context['avg_marks']}%
Assignment Completion: {context['assignment_completion']}%

Attendance by Subject:
{context['attendance_by_subject']}

Marks by Subject:
{context['marks_by_subject']}

Based on this real academic data, provide a JSON response with exactly these fields:
{{
  "risk_level": "LOW" or "MEDIUM" or "HIGH",
  "risk_score": <number 0-100>,
  "reasons": ["reason 1", "reason 2", ...],
  "recommendation": "brief recommendation text"
}}

Scoring guide: HIGH if attendance<65% or marks<50%; MEDIUM if attendance 65-75% or marks 50-60%; LOW otherwise.
"""
        try:
            result = call_gemini_json(prompt)
        except Exception:
            result = fallback_risk_analysis(context)
        result['disclaimer'] = "This is an AI-assisted academic indicator and should be reviewed by authorized faculty."
        result['student_name'] = context['student_name']
        result['data_used'] = {
            "attendance": context['overall_attendance'],
            "avg_marks": context['avg_marks'],
            "assignment_completion": context['assignment_completion']
        }

        # Cache the analysis
        db.ai_analysis.insert_one({
            "student_id": student_id,
            "type": "risk_analysis",
            "result": result,
            "analyzed_at": datetime.utcnow()
        })

        return jsonify(result), 200

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 503
    except RuntimeError as re:
        return jsonify({"error": str(re)}), 503
    except Exception as e:
        return jsonify({"error": "AI service is temporarily unavailable. Please try again later."}), 503


@ai_bp.route('/study-recommendation', methods=['POST'])
@token_required
@roles_allowed('student')
def study_recommendation():
    try:
        db = get_db()
        own_student = db.students.find_one({"user_id": g.user_id})
        if not own_student:
            return jsonify({"error": "Student profile not found."}), 404

        student, context = get_student_context(db, str(own_student['_id']))

        prompt = f"""
You are a personalized academic advisor. Based on the following student data, generate a study recommendation plan.

Student: {context['student_name']}
Overall Attendance: {context['overall_attendance']}%
Average Marks: {context['avg_marks']}%
Assignment Completion: {context['assignment_completion']}%

Subject-wise Performance:
{context['marks_by_subject']}
{context['attendance_by_subject']}

Return a JSON response with exactly these fields:
{{
  "weak_subjects": ["subject1", "subject2"],
  "priorities": ["Priority 1: ...", "Priority 2: ..."],
  "study_hours": <recommended hours per week as number>,
  "tips": ["tip1", "tip2", "tip3"]
}}
"""
        try:
            result = call_gemini_json(prompt)
        except Exception:
            result = fallback_study_recommendation(context)
        result['student_name'] = context['student_name']
        return jsonify(result), 200

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 503
    except RuntimeError as re:
        return jsonify({"error": str(re)}), 503
    except Exception as e:
        return jsonify({"error": "AI service is temporarily unavailable. Please try again later."}), 503


@ai_bp.route('/question-generator', methods=['POST'])
@token_required
@roles_allowed('faculty', 'admin')
def question_generator():
    data = request.get_json()
    subject = data.get('subject', '').strip()
    topic = data.get('topic', '').strip()
    difficulty = data.get('difficulty', 'Medium').strip()
    count = int(data.get('count', 5))
    q_type = data.get('type', 'Mixed')  # MCQ, Short, Descriptive, Programming, Mixed

    if not subject or not topic:
        return jsonify({"error": "Subject and topic are required."}), 400

    try:
        prompt = f"""
You are an expert question paper setter. Generate {count} academic questions for the following:

Subject: {subject}
Topic: {topic}
Difficulty: {difficulty}
Question Type: {q_type}

Return a JSON response with exactly this structure:
{{
  "subject": "{subject}",
  "topic": "{topic}",
  "difficulty": "{difficulty}",
  "questions": [
    {{
      "number": 1,
      "type": "MCQ" or "Short Answer" or "Descriptive" or "Programming",
      "question": "Question text here",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "answer": "Correct answer or hint",
      "marks": <marks allocated>
    }}
  ],
  "disclaimer": "These questions are AI-generated and should be reviewed by faculty before use."
}}

For MCQ include options array. For non-MCQ, options can be an empty array [].
"""
        try:
            result = call_gemini_json(prompt)
        except Exception:
            result = fallback_question_generator(subject, topic, difficulty, count, q_type)
        return jsonify(result), 200

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 503
    except RuntimeError as re:
        return jsonify({"error": str(re)}), 503
    except Exception as e:
        return jsonify({"error": "AI service is temporarily unavailable. Please try again later."}), 503
