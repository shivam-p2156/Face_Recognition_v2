"""
face_engine.py — Face capture, training, and recognition using OpenCV LBPH.
Fixed for Python 3.13 / OpenCV 5 compatibility.
"""

import os
import cv2
import numpy as np
import pickle

DATASET_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "faces")
MODEL_PATH  = os.path.join(os.path.dirname(__file__), "..", "data", "face_model.yml")
LABELS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "labels.pkl")

# ── Haar Cascade — robust path finding ────────────────────────────────────────
def _get_cascade_path():
    # Try cv2.data first
    try:
        p = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(p):
            return p
    except Exception:
        pass
    # Fallback: search inside the cv2 package
    import cv2 as _cv2
    cv2_dir = os.path.dirname(_cv2.__file__)
    for root, dirs, files in os.walk(cv2_dir):
        if "haarcascade_frontalface_default.xml" in files:
            return os.path.join(root, "haarcascade_frontalface_default.xml")
    raise FileNotFoundError(
        "haarcascade_frontalface_default.xml not found.\n"
        "Fix: pip uninstall opencv-python opencv-contrib-python -y\n"
        "     pip install opencv-contrib-python==4.8.1.78"
    )

_CASCADE_PATH = _get_cascade_path()
face_cascade  = cv2.CascadeClassifier(_CASCADE_PATH)


def _ensure_dirs():
    os.makedirs(DATASET_DIR, exist_ok=True)


# ── Capture ────────────────────────────────────────────────────────────────────

def capture_face_samples(user_id: int, name: str, num_samples: int = 60,
                          progress_cb=None) -> int:
    _ensure_dirs()
    user_dir = os.path.join(DATASET_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)

    cap   = cv2.VideoCapture(0)
    count = 0

    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam. Check if it is connected.")

    while count < num_samples:
        ret, frame = cap.read()
        if not ret:
            break

        gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5)

        for (x, y, w, h) in faces:
            count += 1
            face_img = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
            cv2.imwrite(os.path.join(user_dir, f"{count}.jpg"), face_img)
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 220, 90), 2)
            cv2.putText(frame, f"Capturing {count}/{num_samples}",
                        (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 90), 2)
            if progress_cb:
                progress_cb(count, num_samples)

        cv2.putText(frame, f"Registering: {name}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 0), 2)
        cv2.imshow("Face Capture — Press Q to cancel", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    return count


# ── Training ───────────────────────────────────────────────────────────────────

def train_model() -> bool:
    _ensure_dirs()
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    faces, labels = [], []

    for uid_folder in os.listdir(DATASET_DIR):
        uid_path = os.path.join(DATASET_DIR, uid_folder)
        if not os.path.isdir(uid_path):
            continue
        uid = int(uid_folder)
        for img_name in os.listdir(uid_path):
            img = cv2.imread(os.path.join(uid_path, img_name), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                faces.append(img)
                labels.append(uid)

    if not faces:
        return False

    recognizer.train(faces, np.array(labels))
    recognizer.save(MODEL_PATH)
    with open(LABELS_PATH, "wb") as f:
        pickle.dump(labels, f)
    return True


def model_exists() -> bool:
    return os.path.exists(MODEL_PATH)


# ── Recognition ────────────────────────────────────────────────────────────────

def recognize_face(frame, confidence_threshold: float = 70.0):
    if not model_exists():
        return None, None, frame

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(MODEL_PATH)

    gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5)

    result_uid, result_conf = None, None

    for (x, y, w, h) in faces:
        face_img       = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
        uid, conf      = recognizer.predict(face_img)
        recognized     = conf < confidence_threshold
        color          = (0, 220, 90) if recognized else (0, 60, 255)
        label          = f"ID:{uid}  {conf:.1f}" if recognized else "Unknown"

        cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        cv2.putText(frame, label, (x, y-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        if recognized:
            result_uid, result_conf = uid, conf

    return result_uid, result_conf, frame


def delete_user_data(user_id: int):
    import shutil
    user_dir = os.path.join(DATASET_DIR, str(user_id))
    if os.path.isdir(user_dir):
        shutil.rmtree(user_dir)
    train_model()
