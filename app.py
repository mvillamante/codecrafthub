# app.py
# CodeCraftHub - A simple REST API for managing courses stored in a JSON file.
# Requirements implemented:
# - Flask-based CRUD API
# - Data persisted to a JSON file named "courses.json" (root of project)
# - Endpoints under /api/courses and /api/courses/<id>
# - Each course has: id, name, description, target_date (YYYY-MM-DD), status,
#   created_at (timestamp)
# - Proper error handling for missing fields, not found, invalid status, and I/O errors
# - Automatic creation of courses.json if it doesn't exist
# - Comments included for beginners

from flask import Flask, request, jsonify
from datetime import datetime, date
import json
import os

app = Flask(__name__)

# Storage file (root of the project)
COURSES_FILE = 'courses.json'

# Allowed statuses
ALLOWED_STATUSES = {"Not Started", "In Progress", "Completed"}


# -----------------------------
# Helper functions (lightweight, safe)
# -----------------------------

def ensure_storage_file():
    """
    Ensure the storage file exists.
    If missing, create with an empty list [].
    """
    if not os.path.exists(COURSES_FILE):
        try:
            with open(COURSES_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f, indent=2)
        except OSError as e:
            # If we can't create the file, we can't run the API properly.
            # In production you'd log this error.
            raise RuntimeError(f"Failed to create storage file: {e}") from e


def load_courses():
    """
    Read and return the list of courses from the JSON file.
    If the file is empty or invalid, return an empty list.
    """
    try:
        with open(COURSES_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            # If the JSON root isn't a list, treat as empty
            return []
    except FileNotFoundError:
        # If the file somehow doesn't exist (shouldn't happen because we create on startup)
        return []
    except json.JSONDecodeError:
        # Invalid JSON, treat as empty to keep the app running
        return []
    except OSError as e:
        # Unexpected IO error
        raise RuntimeError(f"Error reading storage file: {e}") from e


def save_courses(courses):
    """
    Write the list of courses back to the JSON file.
    Returns True on success, False on write error.
    """
    try:
        with open(COURSES_FILE, 'w', encoding='utf-8') as f:
            json.dump(courses, f, indent=2)
        return True
    except OSError:
        return False


def next_id(courses):
    """
    Compute the next numeric ID (start from 1).
    """
    if not courses:
        return 1
    max_id = max((c.get('id', 0) for c in courses), default=0)
    return max_id + 1


def is_valid_date(iso_date_str):
    """
    Validate date string is in YYYY-MM-DD format.
    """
    try:
        date.fromisoformat(iso_date_str)
        return True
    except ValueError:
        return False


def find_course(courses, course_id):
    """
    Helper to find a course by id.
    """
    for c in courses:
        if c.get('id') == course_id:
            return c
    return None


# -----------------------------
# Initialization
# -----------------------------
# Ensure storage file exists before handling requests
ensure_storage_file()


# -----------------------------
# Routes (REST API)
# All endpoints are under /api/courses and /api/courses/<id>
# Notes:
# - POST /api/courses -> create a new course
# - GET  /api/courses -> get all courses
# - GET  /api/courses/<id> -> get a specific course
# - PUT  /api/courses/<id> -> update a course
# - DELETE /api/courses/<id> -> delete a course
# - created_at is automatically generated on creation
# -----------------------------


@app.route('/api/courses', methods=['POST'])
def add_course():
    """
    Create a new course.
    Required fields in JSON body:
      - name (string)
      - description (string)
      - target_date (string, YYYY-MM-DD)
      - status (one of: Not Started, In Progress, Completed)
    Automatically generates:
      - id
      - created_at
    """
    try:
        courses = load_courses()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    data = request.get_json(silent=True)
    if not data:
        return jsonify({'error': 'Request body must be JSON'}), 400

    name = data.get('name')
    description = data.get('description')
    target_date = data.get('target_date')
    status = data.get('status')

    # Validation for required fields
    if not name:
        return jsonify({'error': 'Missing required field: name'}), 400
    if not description:
        return jsonify({'error': 'Missing required field: description'}), 400
    if not target_date:
        return jsonify({'error': 'Missing required field: target_date'}), 400
    if not is_valid_date(target_date):
        return jsonify({'error': 'target_date must be in format YYYY-MM-DD'}), 400
    if status is None:
        return jsonify({'error': 'Missing required field: status'}), 400
    if status not in ALLOWED_STATUSES:
        return jsonify({'error': f"status must be one of {sorted(ALLOWED_STATUSES)}"}), 400

    course = {
        'id': next_id(courses),
        'name': name,
        'description': description,
        'target_date': target_date,
        'status': status,
        'created_at': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    }

    courses.append(course)
    if not save_courses(courses):
        return jsonify({'error': 'Failed to write data to storage'}), 500

    return jsonify(course), 201


@app.route('/api/courses', methods=['GET'])
def get_all_courses():
    """
    Retrieve all courses.
    """
    try:
        courses = load_courses()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    return jsonify(courses), 200


@app.route('/api/courses/<int:course_id>', methods=['GET'])
def get_course(course_id):
    """
    Retrieve a single course by ID.
    Endpoint: GET /api/courses/<id>
    """
    try:
        courses = load_courses()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    course = find_course(courses, course_id)
    if course is None:
        return jsonify({'error': 'Course not found'}), 404
    return jsonify(course), 200


@app.route('/api/courses/<int:course_id>', methods=['PUT'])
def update_course(course_id):
    """
    Update a course by ID.
    Accepts any subset of fields: name, description, target_date, status.
    Validates date format and status if provided.
    """
    try:
        courses = load_courses()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    course = find_course(courses, course_id)
    if course is None:
        return jsonify({'error': 'Course not found'}), 404

    data = request.get_json(silent=True)
    if not data:
        return jsonify({'error': 'Request body must be JSON'}), 400

    name = data.get('name')
    description = data.get('description')
    target_date = data.get('target_date')
    status = data.get('status')

    # Update fields if provided
    if name is not None:
        course['name'] = name
    if description is not None:
        course['description'] = description
    if target_date is not None:
        if not is_valid_date(target_date):
            return jsonify({'error': 'target_date must be in format YYYY-MM-DD'}), 400
        course['target_date'] = target_date
    if status is not None:
        if status not in ALLOWED_STATUSES:
            return jsonify({'error': f"status must be one of {sorted(ALLOWED_STATUSES)}"}), 400
        course['status'] = status

    if not save_courses(courses):
        return jsonify({'error': 'Failed to write data to storage'}), 500

    return jsonify(course), 200


@app.route('/api/courses/<int:course_id>', methods=['DELETE'])
def delete_course(course_id):
    """
    Delete a course by ID.
    """
    try:
        courses = load_courses()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    course = find_course(courses, course_id)
    if course is None:
        return jsonify({'error': 'Course not found'}), 404

    courses = [c for c in courses if c.get('id') != course_id]
    if not save_courses(courses):
        return jsonify({'error': 'Failed to write data to storage'}), 500

    return jsonify({'message': 'Course deleted'}), 200


# -----------------------------
# Run the app
# -----------------------------
if __name__ == '__main__':
    # Run with Flask's built-in server (for development).
    # Debug mode can be turned on/off via environment variable if desired.
    app.run(debug=True)
