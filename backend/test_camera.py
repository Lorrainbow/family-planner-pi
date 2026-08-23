import time

import requests

from camera_detection import CameraDetection

FLASK_API = "http://localhost:5000"


def main():

    print()
    print("========================================")
    print("       FAMILY PLANNER CAMERA")
    print("========================================")
    print()

    camera = None

    try:

        camera = CameraDetection()

        print()
        print("========================================")
        print("WAITING FOR PEOPLE")
        print("========================================")
        print("Stand in front of the camera.")
        print("Press Ctrl+C to stop.")
        print()

        while True:

            name = camera.detect()

            if name is not None:

                print()
                print("************************************")
                print(
                    f"RECOGNISED PERSON: {name}"
                )
                print("************************************")
                print()

                # Tell the planner backend who's here so the browser can
                # log them in (see /api/login in app.py).
                try:
                    response = requests.post(
                        f"{FLASK_API}/api/login",
                        json={"name": name},
                        timeout=3,
                    )
                    if response.ok:
                        print(f"Backend confirmed login: {response.json()}")
                    else:
                        print(
                            f"Backend REJECTED login (status {response.status_code}): "
                            f"{response.text}"
                        )
                except requests.RequestException as e:
                    print(f"Could not reach planner backend: {e}")

                # This is where your local system can
                # eventually log the person.

                # For now, wait five seconds before
                # looking for another person.

                time.sleep(5)

            else:

                time.sleep(0.2)

    except KeyboardInterrupt:

        print()
        print("Stopping...")

    except Exception as e:

        print()
        print("ERROR:")
        print(e)

        raise

    finally:

        if camera is not None:
            camera.close()


if __name__ == "__main__":
    main()
