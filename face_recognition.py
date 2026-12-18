
import os
import sqlite3
import cv2
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "users.db")

FACE_SIZE = (200, 200)
RECOGNITION_THRESHOLD = 75.0

face_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

eye_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_eye.xml"
)


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_face_database():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS face_samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            face_image BLOB NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()


def detect_faces(image):
    if image is None:
        return []

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    return face_detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80)
    )


def extract_face(image):
    faces = detect_faces(image)

    if len(faces) != 1:
        return None

    x, y, width, height = faces[0]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    face = gray[y:y + height, x:x + width]

    return cv2.resize(face, FACE_SIZE)


def save_face_sample(user_id, face):
    success, encoded = cv2.imencode(".png", face)

    if not success:
        return False

    conn = get_db()
    conn.execute(
        "INSERT INTO face_samples (user_id, face_image) VALUES (?, ?)",
        (user_id, encoded.tobytes())
    )
    conn.commit()
    conn.close()

    return True


def load_training_data(user_id=None):
    conn = get_db()

    if user_id is None:
        rows = conn.execute(
            "SELECT user_id, face_image FROM face_samples"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT user_id, face_image FROM face_samples WHERE user_id = ?",
            (user_id,)
        ).fetchall()

    conn.close()

    faces = []
    labels = []

    for sample_user_id, image_bytes in rows:
        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        face = cv2.imdecode(image_array, cv2.IMREAD_GRAYSCALE)

        if face is not None:
            faces.append(cv2.resize(face, FACE_SIZE))
            labels.append(sample_user_id)

    return faces, np.array(labels, dtype=np.int32)


def train_recognizer(user_id=None):
    faces, labels = load_training_data(user_id)

    if len(faces) < 2:
        raise ValueError("At least two face samples are required.")

    recognizer = cv2.face.LBPHFaceRecognizer_create(
        radius=1,
        neighbors=8,
        grid_x=8,
        grid_y=8
    )

    recognizer.train(faces, labels)
    return recognizer


def recognize_user(user_id, face):
    faces, labels = load_training_data(user_id)

    if len(faces) < 2:
        raise ValueError("Please enroll at least two face samples.")

    recognizer = cv2.face.LBPHFaceRecognizer_create(
        radius=1,
        neighbors=8,
        grid_x=8,
        grid_y=8
    )

    recognizer.train(faces, labels)

    predicted_id, confidence = recognizer.predict(face)

    return {
        "recognized": (
            int(predicted_id) == int(user_id)
            and confidence <= RECOGNITION_THRESHOLD
        ),
        "confidence": float(confidence),
        "threshold": RECOGNITION_THRESHOLD
    }


def check_eye_blink_liveness(frames):
    """
    Educational blink check using OpenCV Haar eye detection.
    Requires an open -> closed -> open eye-detection sequence.
    This is not reliable presentation-attack detection.
    """

    if not isinstance(frames, list) or len(frames) < 10:
        return {
            "passed": False,
            "message": "Not enough camera frames. Please try again."
        }

    states = []

    for frame in frames:
        faces = detect_faces(frame)

        if len(faces) != 1:
            return {
                "passed": False,
                "message": "Keep exactly one face visible."
            }

        x, y, width, height = faces[0]

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        face_roi = gray[y:y + int(height * 0.65), x:x + width]

        eyes = eye_detector.detectMultiScale(
            face_roi,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(15, 15)
        )

        # At least one detected eye is treated as an open-eye frame.
        states.append(len(eyes) >= 1)

    saw_open = False
    saw_closed = False
    blink_detected = False

    for is_open in states:
        if is_open and not saw_open:
            saw_open = True
        elif not is_open and saw_open:
            saw_closed = True
        elif is_open and saw_closed:
            blink_detected = True
            break

    return {
        "passed": blink_detected,
        "message": (
            "Eye blink detected."
            if blink_detected
            else "Blink not detected. Keep your face visible and try again."
        )
    }


def delete_face_samples(user_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM face_samples WHERE user_id = ?",
        (user_id,)
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    initialize_face_database()
    print("Face samples database initialized.")

 


