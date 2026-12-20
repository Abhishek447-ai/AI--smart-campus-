from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId
from datetime import datetime

notices_bp = Blueprint('notices', __name__)

@notices_bp.route('', methods=['GET'])
@token_required
def get_notices():
    try:
        db = get_db()
        query = {}
        # Students only see notices targeting them or "all"
        if g.role == 'student':
            query['target_audience'] = {'$in': ['all', 'student']}
        elif g.role == 'faculty':
            query['target_audience'] = {'$in': ['all', 'faculty']}

        notices = list(db.notices.find(query).sort('date', -1))
        result = []
        for n in notices:
            creator = db.users.find_one({"_id": ObjectId(n.get('created_by', ''))}) if n.get('created_by') else None
            result.append({
                "id": str(n['_id']),
                "title": n['title'],
                "content": n['content'],
                "date": n['date'],
                "priority": n.get('priority', 'Medium'),
                "target_audience": n.get('target_audience', 'all'),
                "created_by_name": creator['name'] if creator else "Admin"
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@notices_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin', 'faculty')
def create_notice():
    data = request.get_json()
    if not data or not data.get('title') or not data.get('content'):
        return jsonify({"error": "Title and content are required."}), 400

    title = data.get('title').strip()
    content = data.get('content').strip()
    priority = data.get('priority', 'Medium')
    target_audience = data.get('target_audience', 'all')
    date = datetime.utcnow().strftime('%Y-%m-%d')

    try:
        db = get_db()
        notice_doc = {
            "title": title,
            "content": content,
            "date": date,
            "priority": priority,
            "target_audience": target_audience,
            "created_by": g.user_id
        }
        result = db.notices.insert_one(notice_doc)

        # Send notifications to targeted users
        if target_audience == 'all':
            users = list(db.users.find({"role": {"$in": ["student", "faculty"]}}))
        elif target_audience == 'student':
            users = list(db.users.find({"role": "student"}))
        else:
            users = list(db.users.find({"role": "faculty"}))

        priority_emoji = "🔴" if priority == "High" else "🟡" if priority == "Medium" else "🟢"
        for u in users:
            if str(u['_id']) != g.user_id:  # Don't notify yourself
                db.notifications.insert_one({
                    "user_id": str(u['_id']),
                    "title": f"New Notice {priority_emoji}",
                    "content": f"{title}",
                    "timestamp": datetime.utcnow(),
                    "is_read": False
                })

        return jsonify({"message": "Notice published and notifications sent.", "id": str(result.inserted_id)}), 201
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@notices_bp.route('/<id>', methods=['DELETE'])
@token_required
@roles_allowed('admin', 'faculty')
def delete_notice(id):
    try:
        db = get_db()
        notice = db.notices.find_one({"_id": ObjectId(id)})
        if not notice:
            return jsonify({"error": "Notice not found."}), 404
        # Only the creator or admin can delete
        if g.role != 'admin' and notice.get('created_by') != g.user_id:
            return jsonify({"error": "You can only delete notices you created."}), 403
        db.notices.delete_one({"_id": ObjectId(id)})
        return jsonify({"message": "Notice deleted."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
