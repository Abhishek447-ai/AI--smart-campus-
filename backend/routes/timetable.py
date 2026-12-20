from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId

timetable_bp = Blueprint('timetable', __name__)

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

@timetable_bp.route('', methods=['GET'])
@token_required
def get_timetable():
    try:
        db = get_db()
        section = request.args.get('section')
        day = request.args.get('day')
        
        query = {}
        if section:
            query['section'] = section
        if day:
            query['day'] = day

        if g.role == 'faculty':
            faculty = db.faculty.find_one({"user_id": g.user_id})
            if faculty:
                query['faculty_id'] = str(faculty['_id'])
        elif g.role == 'student':
            student = db.students.find_one({"user_id": g.user_id})
            if student:
                query['section'] = student.get('section')

        entries = list(db.timetable.find(query))
        result = []
        for e in entries:
            sub = db.subjects.find_one({"_id": ObjectId(e['subject_id'])}) if e.get('subject_id') else None
            fac = db.faculty.find_one({"_id": ObjectId(e['faculty_id'])}) if e.get('faculty_id') else None
            result.append({
                "id": str(e['_id']),
                "day": e['day'],
                "time_slot": e['time_slot'],
                "room": e['room'],
                "section": e['section'],
                "subject_id": e.get('subject_id'),
                "subject_name": sub['name'] if sub else "Unknown",
                "subject_code": sub['code'] if sub else "",
                "faculty_id": e.get('faculty_id'),
                "faculty_name": fac['name'] if fac else "Unknown"
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@timetable_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin')
def create_timetable_entry():
    data = request.get_json()
    required = ['day', 'time_slot', 'subject_id', 'faculty_id', 'room', 'section']
    for r in required:
        if not data.get(r):
            return jsonify({"error": f"Field '{r}' is required."}), 400

    day = data.get('day')
    time_slot = data.get('time_slot')
    subject_id = data.get('subject_id')
    faculty_id = data.get('faculty_id')
    room = data.get('room')
    section = data.get('section')

    if day not in DAYS:
        return jsonify({"error": f"Invalid day. Must be one of: {', '.join(DAYS)}"}), 400

    try:
        db = get_db()

        # --- CONFLICT DETECTION ---
        # 1. Faculty already has a class at this time
        faculty_conflict = db.timetable.find_one({
            "faculty_id": faculty_id,
            "day": day,
            "time_slot": time_slot
        })
        if faculty_conflict:
            fac = db.faculty.find_one({"_id": ObjectId(faculty_id)})
            fac_name = fac['name'] if fac else "This faculty"
            return jsonify({"error": f"Conflict: {fac_name} already has a class scheduled on {day} at {time_slot}."}), 409

        # 2. Room already occupied
        room_conflict = db.timetable.find_one({
            "room": room,
            "day": day,
            "time_slot": time_slot
        })
        if room_conflict:
            return jsonify({"error": f"Conflict: Room '{room}' is already occupied on {day} at {time_slot}."}), 409

        # 3. Section already has a class at this time
        section_conflict = db.timetable.find_one({
            "section": section,
            "day": day,
            "time_slot": time_slot
        })
        if section_conflict:
            return jsonify({"error": f"Conflict: Section '{section}' already has a class scheduled on {day} at {time_slot}."}), 409

        # No conflicts - create entry
        entry = {
            "day": day,
            "time_slot": time_slot,
            "subject_id": subject_id,
            "faculty_id": faculty_id,
            "room": room,
            "section": section
        }
        result = db.timetable.insert_one(entry)
        return jsonify({"message": "Timetable entry created successfully.", "id": str(result.inserted_id)}), 201
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@timetable_bp.route('/<id>', methods=['DELETE'])
@token_required
@roles_allowed('admin')
def delete_timetable_entry(id):
    try:
        db = get_db()
        entry = db.timetable.find_one({"_id": ObjectId(id)})
        if not entry:
            return jsonify({"error": "Timetable entry not found."}), 404
        db.timetable.delete_one({"_id": ObjectId(id)})
        return jsonify({"message": "Timetable entry deleted."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
