import face_recognition

# Ek test image load karo (replace with your image path)
image = face_recognition.load_image_file("test.jpg")

# Face locations detect karo
faces = face_recognition.face_locations(image)

print(f"Detected {len(faces)} face(s)")
