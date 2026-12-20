from flask import Blueprint, request, jsonify
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId

departments_bp = Blueprint('departments', __name__)

@departments_bp.route('', methods=['GET'])
@token_required
def get_departments():
    try:
        db = get_db()
        departments = list(db.departments.find())
        result = []
        for d in departments:
            result.append({
                "id": str(d['_id']),
                "name": d['name'],
                "code": d['code']
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@departments_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin')
def add_department():
    data = request.get_json()
    if not data or not data.get('name') or not data.get('code'):
        return jsonify({"error": "Department name and code are required."}), 400
        
    name = data.get('name').strip()
    code = data.get('code').strip().upper()
    
    try:
        db = get_db()
        existing = db.departments.find_one({"code": code})
        if existing:
            return jsonify({"error": f"Department code {code} already exists."}), 400
            
        new_dept = {
            "name": name,
            "code": code
        }
        result = db.departments.insert_one(new_dept)
        return jsonify({
            "message": "Department created successfully.",
            "id": str(result.inserted_id)
        }), 201
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@departments_bp.route('/<id>', methods=['DELETE'])
@token_required
@roles_allowed('admin')
def delete_department(id):
    try:
        db = get_db()
        dept = db.departments.find_one({"_id": ObjectId(id)})
        if not dept:
            return jsonify({"error": "Department not found."}), 404
            
        db.departments.delete_one({"_id": ObjectId(id)})
        return jsonify({"message": "Department deleted successfully."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
