import math
import time
import board
from datetime import datetime
from pathlib import Path
from PIL import ImageOps
from adafruit_lsm6ds.lsm6dsox import LSM6DSOX
from picamera2 import Picamera2

OUTPUT_SIZE = (1280, 960)
IMAGE_DIR = Path(__file__).resolve().parent / "Images"
ORIGINAL_DIR = Path.home() / "FlatSat_Originals"
FLAT_ROTATION = 0

imu = LSM6DSOX(board.I2C(), address=0x6A)


def get_rotation():
    readings = []

    for _ in range(25):
        readings.append(imu.acceleration)
        time.sleep(0.02)

    x, y, z = [
        sum(axis) / len(readings)
        for axis in zip(*readings)
    ]

    print(f"X: {x:.2f} | Y: {y:.2f} | Z: {z:.2f}")

    if math.hypot(x, y) < 4.0:
        print("Using default orientation.")
        return FLAT_ROTATION

    if abs(x) > abs(y):
        return 0 if x < 0 else 180

    return 270 if y < 0 else 90


def take_photo():
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)

    with Picamera2() as camera:
        config = camera.create_still_configuration(
            main={"size": (2304, 1296)}
        )
        camera.configure(config)
        camera.start()

        print("Camera initialized!")

        for i in range(3, 0, -1):
            print(f"Taking photo in {i}...")
            time.sleep(1)

        rotation = get_rotation()
        photo = camera.capture_image()

    upright = photo.rotate(-rotation, expand=True)

    filename = datetime.now().strftime(
        "Vyoma_%Y%m%d_%H%M%S.jpg"
    )

    upright.save(ORIGINAL_DIR / filename, quality=95)

    landscape = ImageOps.fit(
        upright, OUTPUT_SIZE, centering=(0.5, 0.5)
    )

    landscape.save(IMAGE_DIR / filename, quality=95)

    print("Photo captured successfully!")
    print(f"Rotation: {rotation} degrees clockwise")
    print("Resolution: 1280 x 960")
    print("Aspect Ratio: 4:3 Landscape")
    print(f"Saved: {IMAGE_DIR / filename}")


if __name__ == "__main__":
    take_photo()
