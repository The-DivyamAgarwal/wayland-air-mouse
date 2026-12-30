"""Camera-free gesture tests: python -B -m unittest discover -s tests."""

import runpy
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


def _load_mode():
    # Only the classifier is exercised; camera and desktop imports are inert.
    modules = {name: ModuleType(name) for name in (
        "cv2", "mediapipe", "dbus_next", "dbus_next.aio",
        "dbus_next.constants", "dbus_next.errors",
    )}
    modules["dbus_next"].Message = object
    modules["dbus_next"].MessageType = object
    modules["dbus_next"].Variant = object
    modules["dbus_next.aio"].MessageBus = object
    modules["dbus_next.constants"].BusType = object
    modules["dbus_next.errors"].DBusError = RuntimeError
    with patch.dict(sys.modules, modules):
        return runpy.run_path(str(Path(__file__).resolve().parents[1] / "air_mouse.py"))["mode"]


def _pose(gesture):
    """Create normalized landmarks with straight or curled fingers."""
    def point(x, y):
        return SimpleNamespace(x=x, y=y, z=0.0)

    points = [point(0.5, 0.85) for _ in range(21)]
    extended = {
        "neutral": (0,),
        "palm": (0, 1, 2, 3),
        "fist": (),
        "right": (0, 1, 2),
        "pinch": (0,),
        "scroll": (0, 1),
    }[gesture]
    for finger, x in enumerate((0.38, 0.46, 0.54, 0.62)):
        start = 5 + 4 * finger
        points[start] = point(x, 0.60)
        points[start + 1] = point(x, 0.50)
        points[start + 2] = point(x, 0.40 if finger in extended else 0.60)
        points[start + 3] = point(x, 0.32 if finger in extended else 0.64)

    points[4] = point(0.30, 0.72)
    if gesture == "palm":
        points[8].x -= 0.04
        points[20].x += 0.04
        points[4] = point(0.18, 0.60)
    elif gesture == "fist":
        points[4] = point(0.46, 0.60)
    elif gesture == "right":
        points[4] = point(0.46, 0.32)
    elif gesture == "pinch":
        points[4] = point(points[8].x, points[8].y)
    return points


class GestureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mode = staticmethod(_load_mode())

    def test_gesture_classification(self):
        expected = {
            "neutral": "move",
            "palm": "launcher",
            "fist": "dashboard",
            "right": "right",
            "pinch": "pinch",
            "scroll": "scroll",
        }
        for gesture, mode in expected.items():
            with self.subTest(gesture=gesture):
                self.assertEqual(self.mode(_pose(gesture), 1.0), mode)


if __name__ == "__main__":
    unittest.main()
