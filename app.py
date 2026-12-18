
import os
import base64
import sqlite3
import cv2
import numpy as np

from flask import Flask, jsonify, request, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

from face_recognition import (
    initialize_face_database,
    extract_face,
    save_face_sample,
    delete_face_samples,
    recognize_user,
    check_eye_blink_liveness
)

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "local-development-secret-change-before-deployment"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

CORS(
    app,
    origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    supports_credentials=True
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "users.db")

face_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(users)"
        ).fetchall()
    ]

    if "password_hash" not in columns:
        conn.execute(
            "ALTER TABLE users ADD COLUMN password_hash TEXT"
        )

    conn.commit()
    conn.close()

    initialize_face_database()


initialize_database()


def reset_verification():
    session["face_verified"] = False
    session["liveness_verified"] = False


@app.route("/")
def home():
    return jsonify({
        "message": "Facial Authentication Backend Running!"
    })


@app.route("/health")
def health():
    return jsonify({"status": "OK"})


@app.route("/api/project")
def project():
    return jsonify({
        "project": "Facial Authentication System",
        "backend": "Python Flask",
        "status": "Development"
    })


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters"
        }), 400

    try:
        conn = get_db()

        conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (name, email, generate_password_hash(password))
        )

        conn.commit()
        conn.close()

        return jsonify({
            "message": "Registration successful"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Email already registered"
        }), 409


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    conn.close()

    if (
        not user
        or not user["password_hash"]
        or not check_password_hash(user["password_hash"], password)
    ):
        return jsonify({
            "error": "Invalid email or password"
        }), 401

    session.clear()
    session["user_id"] = user["id"]
    reset_verification()

    return jsonify({
        "message": "Login successful",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    })


@app.route("/api/me")
def current_user():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    conn = get_db()

    user = conn.execute(
        """
        SELECT id, name, email
        FROM users
        WHERE id = ?
        """,
        (session["user_id"],)
    ).fetchone()

    conn.close()

    if not user:
        session.clear()
        return jsonify({"error": "User not found"}), 404

    return jsonify(dict(user))


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "message": "Logged out successfully"
    })


def decode_image(image_data):
    if not isinstance(image_data, str):
        return None

    if "," in image_data:
        image_data = image_data.split(",", 1)[1]

    try:
        image_bytes = base64.b64decode(
            image_data,
            validate=True
        )

        if len(image_bytes) > 2 * 1024 * 1024:
            return None

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        return cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

    except Exception:
        return None


@app.route("/api/face-detect", methods=["POST"])
def face_detect():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    data = request.get_json(silent=True) or {}
    image = decode_image(data.get("image"))

    if image is None:
        return jsonify({"error": "Invalid image"}), 400

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    faces = face_detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(40, 40)
    )

    return jsonify({
        "success": True,
        "face_detected": len(faces) > 0,
        "face_count": len(faces),
        "message": (
            "Face detected"
            if len(faces) > 0
            else "No face detected"
        )
    })


@app.route("/api/face-enroll", methods=["POST"])
def face_enroll():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    data = request.get_json(silent=True) or {}

    if data.get("consent") is not True:
        return jsonify({"error": "Your consent is required"}), 400

    images = data.get("images")

    if not isinstance(images, list) or not 3 <= len(images) <= 10:
        return jsonify({
            "error": "Provide between 3 and 10 face samples"
        }), 400

    processed_faces = []

    for image_data in images:
        image = decode_image(image_data)

        if image is None:
            return jsonify({"error": "Invalid image sample"}), 400

        face = extract_face(image)

        if face is None:
            return jsonify({
                "error": "Each sample must contain exactly one detectable face"
            }), 400

        processed_faces.append(face)

    user_id = session["user_id"]

    try:
        delete_face_samples(user_id)

        saved_count = 0

        for face in processed_faces:
            if save_face_sample(user_id, face):
                saved_count += 1

        if saved_count != len(processed_faces):
            delete_face_samples(user_id)
            return jsonify({"error": "Could not save all samples"}), 500

        reset_verification()

        return jsonify({
            "success": True,
            "message": "Face enrollment completed successfully",
            "samples_saved": saved_count
        }), 201

    except Exception:
        app.logger.exception("Face enrollment failed")
        return jsonify({"error": "Face enrollment failed"}), 500


@app.route("/api/face-enroll", methods=["DELETE"])
def delete_enrollment():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    try:
        delete_face_samples(session["user_id"])
        reset_verification()

        return jsonify({
            "success": True,
            "message": "Face enrollment data deleted successfully"
        })

    except Exception:
        app.logger.exception("Face deletion failed")
        return jsonify({"error": "Could not delete face data"}), 500


@app.route("/api/face-recognize", methods=["POST"])
def face_recognize():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    session["face_verified"] = False
    session["liveness_verified"] = False

    data = request.get_json(silent=True) or {}
    image = decode_image(data.get("image"))

    if image is None:
        return jsonify({"error": "Invalid image"}), 400

    face = extract_face(image)

    if face is None:
        return jsonify({
            "success": False,
            "recognized": False,
            "message": "Exactly one detectable face is required"
        }), 400

    try:
        result = recognize_user(session["user_id"], face)

        if result["recognized"]:
            session["face_verified"] = True

        return jsonify({
            "success": True,
            "recognized": result["recognized"],
            "confidence": result["confidence"],
            "threshold": result["threshold"],
            "message": (
                "Face matched against your enrolled samples"
                if result["recognized"]
                else "No sufficiently close match found"
            )
        })

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        app.logger.exception("Face recognition failed")
        return jsonify({
            "error": "Face recognition could not be completed"
        }), 500


@app.route("/api/liveness-challenge", methods=["GET"])
def liveness_challenge():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    session["liveness_verified"] = False
    session["liveness_challenge"] = True

    return jsonify({
        "success": True,
        "instruction": "Please blink your eyes once."
    })


@app.route("/api/liveness-check", methods=["POST"])
def liveness_check():
    if "user_id" not in session:
        return jsonify({"error": "Please log in first"}), 401

    challenge = session.pop("liveness_challenge", False)

    if not challenge:
        return jsonify({
            "success": False,
            "error": "Start a new liveness check first."
        }), 400

    session["liveness_verified"] = False

    data = request.get_json(silent=True) or {}
    images = data.get("images")

    if not isinstance(images, list) or not 10 <= len(images) <= 25:
        return jsonify({
            "success": False,
            "error": "Provide between 10 and 25 camera frames."
        }), 400

    frames = []

    for image_data in images:
        frame = decode_image(image_data)

        if frame is None:
            return jsonify({
                "success": False,
                "error": "One or more camera frames are invalid."
            }), 400

        frames.append(frame)

    try:
        result = check_eye_blink_liveness(frames)

        if result["passed"]:
            session["liveness_verified"] = True

        return jsonify({
            "success": True,
            "liveness_passed": result["passed"],
            "message": result["message"]
        })

    except Exception:
        app.logger.exception("Eye blink check failed")
        return jsonify({
            "success": False,
            "error": "Eye blink check could not be completed."
        }), 500


@app.route("/api/auth-status", methods=["GET"])
def auth_status():
    if "user_id" not in session:
        return jsonify({
            "authenticated": False,
            "face_verified": False,
            "liveness_verified": False,
            "ready_for_demo": False,
            "message": "Please log in first."
        }), 401

    face_verified = session.get("face_verified", False)
    liveness_verified = session.get("liveness_verified", False)

    ready = face_verified and liveness_verified

    return jsonify({
        "authenticated": True,
        "face_verified": face_verified,
        "liveness_verified": liveness_verified,
        "ready_for_demo": ready,
        "message": (
            "Both verification checks completed."
            if ready
            else "Complete both face and blink verification."
        )
    })


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({"error": "Request is too large"}), 413


if __name__ == "__main__":
    app.run(debug=True, port=5000)
