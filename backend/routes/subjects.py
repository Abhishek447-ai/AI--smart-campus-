from flask import Blueprint, request, jsonify
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from bson import ObjectId

subjects_bp = Blueprint('subjects', __name__)

@subjects_bp.route('', methods=['GET'])
@token_required
def get_subjects():
    try:
        db = get_db()
        dept_id = request.args.get('department_id')
        query = {}
        if dept_id:
            query['department_id'] = dept_id
            
        subjects = list(db.subjects.find(query))
        result = []
        for s in subjects:
            dept = db.departments.find_one({"_id": ObjectId(s['department_id'])})
            result.append({
                "id": str(s['_id']),
                "name": s['name'],
                "code": s['code'],
                "department_id": s['department_id'],
                "department_name": dept['name'] if dept else "Unknown"
            })
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@subjects_bp.route('', methods=['POST'])
@token_required
@roles_allowed('admin')
def add_subject():
    data = request.get_json()
    if not data or not data.get('name') or not data.get('code') or not data.get('department_id'):
        return jsonify({"error": "Subject name, code, and department ID are required."}), 400
        
    name = data.get('name').strip()
    code = data.get('code').strip().upper()
    dept_id = data.get('department_id').strip()
    
    try:
        db = get_db()
        dept = db.departments.find_one({"_id": ObjectId(dept_id)})
        if not dept:
            return jsonify({"error": "Department does not exist."}), 400
            
        existing = db.subjects.find_one({"code": code})
        if existing:
            return jsonify({"error": f"Subject code {code} already exists."}), 400
            
        new_subject = {
            "name": name,
            "code": code,
            "department_id": dept_id
        }
        result = db.subjects.insert_one(new_subject)
        return jsonify({
            "message": "Subject created successfully.",
            "id": str(result.inserted_id)
        }), 201
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@subjects_bp.route('/<id>', methods=['DELETE'])
@token_required
@roles_allowed('admin')
def delete_subject(id):
    try:
        db = get_db()
        subject = db.subjects.find_one({"_id": ObjectId(id)})
        if not subject:
            return jsonify({"error": "Subject not found."}), 404
            
        db.subjects.delete_one({"_id": ObjectId(id)})
        return jsonify({"message": "Subject deleted successfully."}), 200
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500
