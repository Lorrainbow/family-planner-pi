import cv2
import os

FACE_DETECTOR = "models/face_detect_yunet_2023mar.onnx"
FACE_RECOGNIZER = "models/face_recognition_sface_2021dec.onnx"
PEOPLE_DIR = "people"

detector = cv2.FaceDetectorYN.create(
    FACE_DETECTOR,
    "",
    (320, 320),
    0.85,
    0.3,
    5000
)

recognizer = cv2.FaceRecognizerSF.create(
    FACE_RECOGNIZER,
    ""
)

known_people = {}

for filename in sorted(os.listdir(PEOPLE_DIR)):

    if not filename.lower().endswith(
        (".jpg", ".jpeg", ".png")
    ):
        continue

    name = os.path.splitext(filename)[0]

    path = os.path.join(
        PEOPLE_DIR,
        filename
    )

    image = cv2.imread(path)

    if image is None:
        print("Could not load:", path)
        continue

    print(f"Loading {name}...")

    # Resize to exactly 320x320.
    # This avoids the OpenCV 4.6/YuNet
    # shape mismatch.
    small = cv2.resize(
        image,
        (320, 320)
    )

    detector.setInputSize(
        (320, 320)
    )

    _, faces = detector.detect(small)

    if faces is None or len(faces) == 0:

        print(
            f"  NO FACE FOUND: {name}"
        )

        continue

    # Largest face
    face = max(
        faces,
        key=lambda f: f[2] * f[3]
    )

    # IMPORTANT:
    # YuNet's coordinates now refer to the 320x320
    # resized image, so recognition must also use
    # that image.
    feature = recognizer.feature(
        small,
        face
    )

    known_people[name] = feature

    print(
        f"  Loaded {name}"
    )


print()
print("==============================")
print(
    "People loaded:",
    list(known_people.keys())
)
print("==============================")