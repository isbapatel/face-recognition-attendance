import os
import base64
import cv2
import numpy as np
import face_recognition
import qrcode
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# Ensure folders exist
os.makedirs("known_faces", exist_ok=True)
os.makedirs("qr_codes", exist_ok=True)


# --------------------------
# Load Known Faces Function
# --------------------------
def load_known_faces():
    known_encodings = []
    known_names = []

    for filename in os.listdir("known_faces"):
        if filename.lower().endswith((".jpg", ".jpeg", ".png")):
            filepath = os.path.join("known_faces", filename)

            # Load image with face_recognition
            image = face_recognition.load_image_file(filepath)

            # ✅ Convert to RGB if needed
            if image.ndim == 2:  # grayscale
                image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
            elif image.shape[2] == 4:  # RGBA
                image = cv2.cvtColor(image, cv2.COLOR_RGBA2RGB)

            encodings = face_recognition.face_encodings(image)
            if len(encodings) > 0:
                known_encodings.append(encodings[0])
                known_names.append(os.path.splitext(filename)[0])

    return known_encodings, known_names


# --------------------------
# Home Page
# --------------------------
@app.route("/")
def index():
    return render_template("index.html")


# --------------------------
# Login (Capture Photo + Save + QR)
# --------------------------
@app.route("/login", methods=["POST"])
def login():
    username = request.form["username"]
    image_data = request.form["image"]

    # Decode base64 image
    image_data = image_data.split(",")[1]
    image_bytes = base64.b64decode(image_data)

    filepath = f"known_faces/{username}.jpg"
    with open(filepath, "wb") as f:
        f.write(image_bytes)

    # Generate QR Code
    qr = qrcode.make(username)
    qr.save(f"qr_codes/{username}_qr.png")

    print(f"📸 Photo saved for {username}!")
    print(f"🚀 QR Code saved for {username}!")

    return "User enrolled successfully!"


# --------------------------
# Recognize Faces (Live Attendance)
# --------------------------
@app.route("/recognize", methods=["POST"])
def recognize_and_log():
    image_data_url = request.form["image"]

    recognized_faces = process_image_for_recognition(image_data_url)

    return jsonify({"recognized": recognized_faces})


# --------------------------
# Process Recognition
# --------------------------
def process_image_for_recognition(image_data_url):
    image_data = image_data_url.split(",")[1]
    image_bytes = base64.b64decode(image_data)
    np_arr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    # Convert BGR → RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # Load known faces
    known_encodings, known_names = load_known_faces()

    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

    recognized_names = []

    for face_encoding in face_encodings:
        matches = face_recognition.compare_faces(known_encodings, face_encoding)
        name = "Unknown"

        if True in matches:
            first_match_index = matches.index(True)
            name = known_names[first_match_index]

        recognized_names.append(name)

    return recognized_names


# --------------------------
# Enroll Route (Optional Separate)
# --------------------------
@app.route("/enroll", methods=["POST"])
def enroll():
    username = request.form["username"]
    image_data = request.form["image"]

    image_data = image_data.split(",")[1]
    image_bytes = base64.b64decode(image_data)

    filepath = f"known_faces/{username}.jpg"
    with open(filepath, "wb") as f:
        f.write(image_bytes)

    qr = qrcode.make(username)
    qr.save(f"qr_codes/{username}_qr.png")

    return "Enrollment complete!"


# --------------------------
# Run Flask
# --------------------------
if __name__ == "__main__":
    app.run(debug=True)
