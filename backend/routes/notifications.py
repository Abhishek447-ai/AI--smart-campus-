from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required
from bson import ObjectId

notifications_bp = Blueprint('notifications', __name__)

@notifications_bp.route('', methods=['GET'])
@token_required
def get_notifications():
    try:
        db = get_db()
        notes = list(db.notifications.find({"user_id": g.user_id}).sort("timestamp", -1).limit(20))
        result = []
        for n in notes:
            result.append({
                "id": str(n['_id']),
                "title": n['title'],
                "content": n['content'],
                "timestamp": n['timestamp'].strftime('%Y-%m-%d %H:%M'),
                "is_read": n.get('is_read', False)
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@notifications_bp.route('/mark-read', methods=['POST'])
@token_required
def mark_notifications_read():
    try:
        db = get_db()
        db.notifications.update_many(
            {"user_id": g.user_id, "is_read": False},
            {"$set": {"is_read": True}}
        )
        return jsonify({"message": "All notifications marked as read."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@notifications_bp.route('/unread-count', methods=['GET'])
@token_required
def get_unread_count():
    try:
        db = get_db()
        count = db.notifications.count_documents({"user_id": g.user_id, "is_read": False})
        return jsonify({"count": count}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
