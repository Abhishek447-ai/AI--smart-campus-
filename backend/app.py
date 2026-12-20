import os
from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

from routes.auth import auth_bp
from routes.students import students_bp
from routes.faculty import faculty_bp
from routes.departments import departments_bp
from routes.subjects import subjects_bp
from routes.attendance import attendance_bp
from routes.marks import marks_bp
from routes.assignments import assignments_bp
from routes.timetable import timetable_bp
from routes.notices import notices_bp
from routes.notifications import notifications_bp
from routes.analytics import analytics_bp
from routes.ai import ai_bp
from routes.iot import iot_bp

from database.db import get_db

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "supersecretjwtkeyforcampusmanagement123")

# Register all blueprints
app.register_blueprint(auth_bp,          url_prefix='/api/auth')
app.register_blueprint(students_bp,      url_prefix='/api/students')
app.register_blueprint(faculty_bp,       url_prefix='/api/faculty')
app.register_blueprint(departments_bp,   url_prefix='/api/departments')
app.register_blueprint(subjects_bp,      url_prefix='/api/subjects')
app.register_blueprint(attendance_bp,    url_prefix='/api/attendance')
app.register_blueprint(marks_bp,         url_prefix='/api/marks')
app.register_blueprint(assignments_bp,   url_prefix='/api/assignments')
app.register_blueprint(timetable_bp,     url_prefix='/api/timetable')
app.register_blueprint(notices_bp,       url_prefix='/api/notices')
app.register_blueprint(notifications_bp, url_prefix='/api/notifications')
app.register_blueprint(analytics_bp,     url_prefix='/api/analytics')
app.register_blueprint(ai_bp,            url_prefix='/api/ai')
app.register_blueprint(iot_bp,           url_prefix='/api/iot')

@app.route('/api/health', methods=['GET'])
def health():
    try:
        db = get_db()
        db.command("ping")
        return jsonify({"status": "healthy", "database": "connected",
                        "message": "Smart Campus Full Backend is running."}), 200
    except Exception:
        return jsonify({"status": "unhealthy", "database": "disconnected",
                        "error": "Unable to connect to MongoDB. Please check the MongoDB connection string in `backend/.env`."}), 500

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "The requested API endpoint was not found."}), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "An unexpected internal server error occurred."}), 500

if __name__ == '__main__':
    print("\n" + "="*55)
    print("  AI-Enabled Smart Campus Backend (Full Project)")
    print("  Running on: http://127.0.0.1:5000")
    print("  To stop: Press Ctrl + C")
    print("="*55 + "\n")
    app.run(host='127.0.0.1', port=5000, debug=True)
