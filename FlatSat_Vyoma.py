#!/usr/bin/env python3
"""Vyoma FlatSat: shake to take a 4:3 photo. Based on the BWSI Edly starter.
Run with --once for a single successful shot, or Ctrl+C to stop the loop.
"""

import argparse
import math
import time
from datetime import datetime
from pathlib import Path

from PIL import ImageOps

# VARIABLES: tune these on the assembled FlatSat.
NAME = "GauravB"  # First name and last initial
THRESHOLD = 15.0  # m/s^2; measured rest was about 9.56
PAUSE = 5.0       # seconds to aim after a shake
SAMPLE_PERIOD = 0.02
REPO_PATH = Path(__file__).resolve().parent
FOLDER_PATH = REPO_PATH / "Images"
ORIGINALS = Path.home() / "FlatSat_Originals"
OUTPUT_SIZE = (1280, 960)
FLAT_ROTATION = 0  # Default when looking straight up or down


def img_gen(name):
    return datetime.now().strftime(f"Vyoma_{name}_%Y%m%d_%H%M%S_%f.jpg")


def rotation_cw(x, y):
    """Clockwise correction for our camera mount, in 90-degree steps."""
    if math.hypot(x, y) < 4.0:
        # Gravity cannot tell us which way is up in a straight-down photo.
        return FLAT_ROTATION
    if abs(abs(x) - abs(y)) < 0.6:
        return None  # Between two orientations: wait for a clearer reading.
    if abs(x) > abs(y):
        return 0 if x < 0 else 180
    return 270 if y < 0 else 90


def stable_rotation(imu):
    """Wait up to 8 s for a steady half-second of gravity readings."""
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        samples = []
        for _ in range(25):
            samples.append(imu.acceleration)
            time.sleep(SAMPLE_PERIOD)
        avg = tuple(sum(axis) / len(samples) for axis in zip(*samples))
        if not 8.5 <= math.hypot(*avg) <= 11.0:
            continue
        if any(math.dist(v, avg) > 0.9 for v in samples):
            continue
        rotation = rotation_cw(avg[0], avg[1])
        if rotation is not None:
            if math.hypot(*avg[:2]) < 4.0:
                print("Lens near vertical: using default rotation.", flush=True)
            return rotation
    return None


def save_photo(photo, rotation, name):
    # Pillow uses positive angles for counterclockwise rotation.
    upright = photo.rotate(-rotation, expand=True)
    filename = img_gen(name)
    ORIGINALS.mkdir(parents=True, exist_ok=True)
    FOLDER_PATH.mkdir(parents=True, exist_ok=True)
    upright.save(ORIGINALS / filename, quality=95)
    # Center-crop AFTER rotating. The backup retains the entire field of view.
    landscape = ImageOps.fit(upright, OUTPUT_SIZE)
    landscape.save(FOLDER_PATH / filename, quality=95)
    print(f"Rotation: {rotation} degrees clockwise")
    print("Uncropped:", ORIGINALS / filename)
    print("4:3 photo:", FOLDER_PATH / filename, flush=True)


def take_photo(accel_gyro, picam2, once=False):
    """Edly loop: read the IMU, check for a shake, pause, capture and save."""
    while True:
        # Do not arm during startup motion or immediately after a long shake.
        print("Hold steady to arm.", flush=True)
        while stable_rotation(accel_gyro) is None:
            print("Still waiting. Hold steady away from a 45-degree roll.", flush=True)

        print("Ready. Give the FlatSat a brief shake.", flush=True)
        while True:
            accelx, accely, accelz = accel_gyro.acceleration
            magnitude = math.hypot(accelx, accely, accelz)
            if magnitude > THRESHOLD:
                print(f"Shake: {magnitude:.2f} m/s^2. Aim and hold still.", flush=True)
                break
            time.sleep(SAMPLE_PERIOD)

        time.sleep(PAUSE)
        rotation = stable_rotation(accel_gyro)
        if rotation is None:
            print("No stable angle. Skipping this shot and waiting to rearm.")
            continue

        photo = picam2.capture_image()
        save_photo(photo, rotation, NAME)
        # Uploads are manual: no credentials, commits or network calls here.
        if once:
            return
        time.sleep(1.0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Exit after one saved photo")
    args = parser.parse_args()

    import board
    from adafruit_lsm6ds.lsm6dsox import LSM6DSOX
    from picamera2 import Picamera2

    accel_gyro = LSM6DSOX(board.I2C(), address=0x6A)
    with Picamera2() as picam2:
        config = picam2.create_still_configuration(main={"size": (2304, 1296)})
        picam2.configure(config)
        picam2.start()
        time.sleep(2.0)  # Give auto-exposure and focus time to settle.
        take_photo(accel_gyro, picam2, once=args.once)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
