import os
import time

import cv2
import numpy as np

from picamera2 import Picamera2
from picamera2.devices import IMX500
from picamera2.devices.imx500 import NetworkIntrinsics


class CameraDetection:

    MODEL_PATH = (
        "/usr/share/imx500-models/"
        "imx500_network_ssd_mobilenetv2_fpnlite_320x320_pp.rpk"
    )

    PEOPLE_DIR = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "people"
    )

    PERSON_THRESHOLD = 0.55
    FACE_THRESHOLD = 70.0

    def __init__(self):

        print("Initialising Raspberry Pi AI Camera...", flush=True)

        # --------------------------------------------------
        # IMX500
        # --------------------------------------------------

        self.imx500 = IMX500(self.MODEL_PATH)

        self.intrinsics = self.imx500.network_intrinsics

        if not self.intrinsics:
            self.intrinsics = NetworkIntrinsics()
            self.intrinsics.task = "object detection"

        elif self.intrinsics.task != "object detection":
            raise RuntimeError(
                "The IMX500 model is not an object detection model."
            )

        # --------------------------------------------------
        # Labels
        # --------------------------------------------------

        if self.intrinsics.labels is None:

            labels_file = (
                "/usr/share/rpi-camera-assets/coco_labels.txt"
            )

            if os.path.exists(labels_file):

                with open(labels_file, "r") as f:
                    self.intrinsics.labels = f.read().splitlines()

            else:

                raise RuntimeError(
                    "Could not find coco_labels.txt"
                )

        self.intrinsics.update_with_defaults()

        print(
            f"Model: {self.MODEL_PATH}",
            flush=True
        )

        print(
            f"Detection threshold: "
            f"{self.PERSON_THRESHOLD}",
            flush=True
        )

        # --------------------------------------------------
        # Camera
        # --------------------------------------------------

        self.picam2 = Picamera2(
            self.imx500.camera_num
        )

        config = self.picam2.create_preview_configuration(
            main={
                "size": (1280, 720)
            },
            controls={
                "FrameRate": self.intrinsics.inference_rate
            },
            buffer_count=12
        )

        self.picam2.configure(config)

        # --------------------------------------------------
        # Face detector
        # --------------------------------------------------

        haar_paths = [
            "/usr/share/opencv4/haarcascades/"
            "haarcascade_frontalface_default.xml",

            "/usr/share/opencv/haarcascades/"
            "haarcascade_frontalface_default.xml",
        ]

        haar_path = None

        for path in haar_paths:

            if os.path.exists(path):
                haar_path = path
                break

        if haar_path is None:

            raise RuntimeError(
                "Could not find "
                "haarcascade_frontalface_default.xml"
            )

        print(
            f"Face detector: {haar_path}",
            flush=True
        )

        self.face_detector = cv2.CascadeClassifier(
            haar_path
        )

        if self.face_detector.empty():

            raise RuntimeError(
                "OpenCV failed to load the face detector."
            )

        # --------------------------------------------------
        # Face recognition
        # --------------------------------------------------

        if not hasattr(cv2, "face"):

            raise RuntimeError(
                "Your OpenCV installation does not contain "
                "cv2.face.\n"
                "LBPH face recognition is therefore unavailable."
            )

        self.face_recognizer = (
            cv2.face.LBPHFaceRecognizer_create(
                radius=1,
                neighbors=8,
                grid_x=8,
                grid_y=8
            )
        )

        # --------------------------------------------------
        # Train known people
        # --------------------------------------------------

        self.people = []
        self.label_to_name = {}

        self.train_faces()

        # --------------------------------------------------
        # Start camera
        # --------------------------------------------------

        print(
            "Loading network firmware...",
            flush=True
        )

        self.imx500.show_network_fw_progress_bar()

        print(
            "Starting camera...",
            flush=True
        )

        self.picam2.start(
            show_preview=True
        )

        time.sleep(2)

        print(
            "Camera started.",
            flush=True
        )

        print(
            "Known people:",
            ", ".join(self.people),
            flush=True
        )

    # ======================================================
    # TRAIN FACE RECOGNITION
    # ======================================================

    def train_faces(self):

        if not os.path.isdir(self.PEOPLE_DIR):

            raise RuntimeError(
                f"People directory does not exist:\n"
                f"{self.PEOPLE_DIR}"
            )

        images = []
        labels = []

        next_label = 0

        for filename in sorted(
            os.listdir(self.PEOPLE_DIR)
        ):

            if not filename.lower().endswith(
                (".jpg", ".jpeg", ".png")
            ):
                continue

            name = os.path.splitext(
                filename
            )[0]

            path = os.path.join(
                self.PEOPLE_DIR,
                filename
            )

            print(
                f"Loading {name}...",
                flush=True
            )

            image = cv2.imread(
                path,
                cv2.IMREAD_GRAYSCALE
            )

            if image is None:

                print(
                    f"  Could not read {path}",
                    flush=True
                )

                continue

            faces = self.find_faces(image)

            if len(faces) == 0:

                print(
                    f"  NO FACE FOUND in {filename}",
                    flush=True
                )

                continue

            # Largest face

            x, y, w, h = max(
                faces,
                key=lambda f: f[2] * f[3]
            )

            face = image[
                y:y + h,
                x:x + w
            ]

            face = cv2.resize(
                face,
                (200, 200)
            )

            face = cv2.equalizeHist(face)

            label = next_label

            self.label_to_name[label] = name
            self.people.append(name)

            images.append(face)
            labels.append(label)

            next_label += 1

            print(
                f"  Loaded {name}",
                flush=True
            )

        if not images:

            raise RuntimeError(
                "No usable face photographs were found."
            )

        self.face_recognizer.train(
            images,
            np.array(
                labels,
                dtype=np.int32
            )
        )

        print(
            f"Face recogniser trained with "
            f"{len(images)} person(s).",
            flush=True
        )

    # ======================================================
    # FACE DETECTION
    # ======================================================

    def find_faces(self, image):

        # Make a smaller image for faster detection.

        small = cv2.resize(
            image,
            None,
            fx=0.5,
            fy=0.5
        )

        faces = self.face_detector.detectMultiScale(
            small,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(40, 40)
        )

        # Convert coordinates back to original size.

        return [
            (
                int(x * 2),
                int(y * 2),
                int(w * 2),
                int(h * 2)
            )
            for x, y, w, h in faces
        ]

    # ======================================================
    # AI CAMERA DETECTION
    # ======================================================

    def detect_person(self):

        metadata = (
            self.picam2.capture_metadata()
        )

        outputs = self.imx500.get_outputs(
            metadata,
            add_batch=True
        )

        if outputs is None:
            return False

        boxes = outputs[0][0]
        scores = outputs[1][0]
        classes = outputs[2][0]

        threshold = self.PERSON_THRESHOLD

        # These are the same coordinate transformations
        # used by the official Raspberry Pi example.

        if self.intrinsics.bbox_normalization:

            input_w, input_h = (
                self.imx500.get_input_size()
            )

            boxes = boxes / input_h

        if self.intrinsics.bbox_order == "xy":

            boxes = boxes[
                :,
                [1, 0, 3, 2]
            ]

        found_person = False

        for box, score, category in zip(
            boxes,
            scores,
            classes
        ):

            score = float(score)
            category = int(category)

            if score < threshold:
                continue

            if category < 0:
                continue

            if category >= len(
                self.intrinsics.labels
            ):
                continue

            label = self.intrinsics.labels[
                category
            ]

            print(
                f"AI: {label} "
                f"{score:.2f}",
                flush=True
            )

            if label.lower() == "person":

                found_person = True

        return found_person

    # ======================================================
    # CAPTURE IMAGE
    # ======================================================

    def capture_image(self):

        image = self.picam2.capture_array(
            "main"
        )

        # Picamera2 is configured as XBGR8888.

        if image.shape[2] == 4:

            gray = cv2.cvtColor(
                image,
                cv2.COLOR_BGRA2GRAY
            )

        else:

            gray = cv2.cvtColor(
                image,
                cv2.COLOR_BGR2GRAY
            )

        return gray

    # ======================================================
    # RECOGNISE PERSON
    # ======================================================

    def process_image(self, image):

        faces = self.find_faces(image)

        print(
            f"Faces found: {len(faces)}",
            flush=True
        )

        if not faces:

            print(
                "Person detected but no face found.",
                flush=True
            )

            return None

        # Use largest face.

        x, y, w, h = max(
            faces,
            key=lambda f: f[2] * f[3]
        )

        face = image[
            y:y + h,
            x:x + w
        ]

        face = cv2.resize(
            face,
            (200, 200)
        )

        face = cv2.equalizeHist(face)

        label, distance = (
            self.face_recognizer.predict(
                face
            )
        )

        name = self.label_to_name.get(
            label
        )

        print(
            f"Face match: {name} "
            f"distance={distance:.2f}",
            flush=True
        )

        if (
            name is not None
            and distance <= self.FACE_THRESHOLD
        ):

            return name

        return None

    # ======================================================
    # ONE COMPLETE DETECTION
    # ======================================================

    def detect(self):

        print(
            "Checking camera...",
            flush=True
        )

        if not self.detect_person():

            return None

        print(
            "PERSON DETECTED",
            flush=True
        )

        # Give the camera a moment to get a good frame.

        time.sleep(0.2)

        image = self.capture_image()

        return self.process_image(image)

    # ======================================================
    # STOP
    # ======================================================

    def close(self):

        print(
            "Stopping camera...",
            flush=True
        )

        try:
            self.picam2.stop()
        except Exception:
            pass