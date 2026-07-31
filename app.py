# app.py
# Simple Flask REST API to manage "CodeCraftHub" courses
# - Data stored in a JSON file named "courses.json"
# - Full CRUD: Create, Read (all and by id), Update, Delete
# - Validation for required fields, date format, and allowed statuses
# - Automatic creation of courses.json if it doesn't exist
# - Basic error handling for common file and input errors
# - Lightweight, beginner-friendly structure

from flask import Flask, request, jsonify
import os
import json
import threading
from datetime import datetime

app = Flask(__name__)

# File where courses are stored (in the same directory as this script)
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'courses.json')

# Simple thread lock to avoid race conditions when multiple requests try to read/write the file
LOCK = threading.Lock()

# Allowed statuses for a course
ALLOWED_STATUSES = {"Not Started", "In Progress", "Completed"}


# 1 Helper: Ensure the data file exists. Create with an empty list if missing.
def ensure_data_file():
    dirpath = os.path.dirname(DATA_FILE)
    if dirpath and not os.path.exists(dirpath):
        os.makedirs(dirpath, exist_ok=True)
    if not os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f)
        except Exception as e:
            # In a real app you might log this
            raise e


# 2 Helper: Load courses from the JSON file
def load_courses():
    with LOCK:
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
                else:
                    # If the file doesn't contain a list, reset
                    return []
        except FileNotFoundError:
            # If the file is missing (shouldn't happen after ensure_data_file), treat as empty
            return []
        except json.JSONDecodeError:
            # If the JSON is corrupted, treat as empty for safety
            return []
        except Exception as e:
            # Propagate unexpected file errors to caller for proper 500 response
            raise e


# 3 Helper: Save courses to the JSON file
def save_courses(data):
    with LOCK:
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            # Propagate error so the route can respond with 500
            raise e


# 4 Helper: Generate a new ID (auto-increment starting from 1)
def generate_id(data):
    if not data:
        return 1
    max_id = max((item.get('id', 0) for item in data), default=0)
    return max_id + 1


# 5 Helper: Validate that a date string is in YYYY-MM-DD format
def is_valid_date(date_str):
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True
    except ValueError:
        return False


# 6 Route: Create a new course
# POST /api/courses
@app.route('/api/courses', methods=['POST'])
def create_course():
    # Ensure the data file exists before attempting to read/write
    ensure_data_file()

    # Get JSON body
    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    # Extract required fields
    name = payload.get('name')
    description = payload.get('description')
    target_date = payload.get('target_date')
    status = payload.get('status')

    # Basic validation: required fields
    if not all([name, description, target_date, status]):
        return jsonify({"error": "Missing required fields: name, description, target_date, and status are required"}), 400

    # Validate status value
    if status not in ALLOWED_STATUSES:
        return jsonify({"error": f"Invalid status. Allowed: {', '.join(ALLOWED_STATUSES)}"}), 400

    # Validate date format
    if not is_valid_date(target_date):
        return jsonify({"error": "Invalid target_date. Use format YYYY-MM-DD"}), 400

    # Load existing data and append new course
    try:
        courses = load_courses()
        new_id = generate_id(courses)
        created_at = datetime.utcnow().isoformat() + 'Z'  # UTC timestamp in ISO 8601
        new_course = {
            "id": new_id,
            "name": name,
            "description": description,
            "target_date": target_date,
            "status": status,
            "created_at": created_at
        }
        courses.append(new_course)
        save_courses(courses)
        return jsonify(new_course), 201
    except Exception as e:
        # File read/write error
        return jsonify({"error": f"Failed to write data: {str(e)}"}), 500


# 7 Route: Get all courses
# GET /api/courses
@app.route('/api/courses', methods=['GET'])
def get_all_courses():
    ensure_data_file()
    try:
        courses = load_courses()
        return jsonify(courses), 200
    except Exception as e:
        return jsonify({"error": f"Failed to read data: {str(e)}"}), 500


# 8 Route: Get a specific course by id
# GET /api/courses/<id>
@app.route('/api/courses/<int:course_id>', methods=['GET'])
def get_course(course_id):
    ensure_data_file()
    try:
        courses = load_courses()
        course = next((c for c in courses if c.get('id') == course_id), None)
        if course is None:
            return jsonify({"error": "Course not found"}), 404
        return jsonify(course), 200
    except Exception as e:
        return jsonify({"error": f"Failed to read data: {str(e)}"}), 500


# 9 Route: Update a course
# PUT /api/courses/  (note the trailing slash to match the requested endpoint)
# Request body must include "id" and any fields to update
@app.route('/api/courses/', methods=['PUT'])
def update_course():
    ensure_data_file()

    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    course_id = payload.get('id')
    if course_id is None:
        return jsonify({"error": "Missing field: id"}), 400

    try:
        courses = load_courses()
        index = next((i for i, c in enumerate(courses) if c.get('id') == course_id), None)
        if index is None:
            return jsonify({"error": "Course not found"}), 404

        course = courses[index]

        # Optional updates (partial updates allowed)
        if 'name' in payload:
            if not payload['name']:
                return jsonify({"error": "Name cannot be empty"}), 400
            course['name'] = payload['name']

        if 'description' in payload:
            if not payload['description']:
                return jsonify({"error": "Description cannot be empty"}), 400
            course['description'] = payload['description']

        if 'target_date' in payload:
            if not is_valid_date(payload['target_date']):
                return jsonify({"error": "Invalid target_date. Use format YYYY-MM-DD"}), 400
            course['target_date'] = payload['target_date']

        if 'status' in payload:
            if payload['status'] not in ALLOWED_STATUSES:
                return jsonify({"error": f"Invalid status. Allowed: {', '.join(ALLOWED_STATUSES)}"}), 400
            course['status'] = payload['status']

        # Do not modify created_at on update
        courses[index] = course
        save_courses(courses)
        return jsonify(course), 200
    except Exception as e:
        return jsonify({"error": f"Failed to update data: {str(e)}"}), 500


# 10 Route: Delete a course
# DELETE /api/courses/  (payload must include "id")
@app.route('/api/courses/', methods=['DELETE'])
def delete_course():
    ensure_data_file()

    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    course_id = payload.get('id')
    if course_id is None:
        return jsonify({"error": "Missing field: id"}), 400

    try:
        courses = load_courses()
        index = next((i for i, c in enumerate(courses) if c.get('id') == course_id), None)
        if index is None:
            return jsonify({"error": "Course not found"}), 404

        deleted = courses.pop(index)
        save_courses(courses)
        return jsonify({"message": "Course deleted", "course": deleted}), 200
    except Exception as e:
        return jsonify({"error": f"Failed to delete data: {str(e)}"}), 500


# 11 Run the app
if __name__ == '__main__':
    # Ensure data file exists before starting
    ensure_data_file()
    app.run(debug=True)