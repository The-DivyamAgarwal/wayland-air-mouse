# Air Mouse

Move your index finger in front of your camera to move the pointer. Bring your
thumb and index fingertip together to click. Press **Q** or **Esc** in the
camera preview to quit, or **Ctrl+C** in the terminal if no preview appears.
The camera feed is processed locally and is not recorded or sent anywhere.

| Gesture | Action |
| --- | --- |
| Quick thumb-index pinch | Left click |
| Hold thumb-index pinch | Drag |
| Pinch thumb to index, middle, and ring fingers | Right click |
| Extend index and middle fingers | Scroll |
| Spread or close both hands | Zoom in or out with Ctrl + / Ctrl - |
| Open palm | App launcher |
| Closed fist | Desktop overview |

On Wayland, the desktop will ask you to allow pointer and keyboard control when
the app starts. Approve that prompt; keyboard access is used only for the
launcher, desktop overview, and zoom shortcuts. The permission lasts while the
app is running. The floating cyan HUD includes a camera view, tracking reticle,
live gesture mode, and gesture legend. Open-palm and fist shortcuts require a
steady pose for about two-thirds of a second. Pose checks compare finger bend
and hand proportions, so they do not depend on the hand's size in the frame.

## Start

Install Python 3.10–3.12, then run these commands in the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python air_mouse.py
```

Air Mouse uses the Wayland Remote Desktop portal and is intended for Linux
Wayland desktops.

The launcher and overview gestures use the desktop's **Super+A** and **Super**
shortcuts. The zoom gesture sends **Ctrl+Plus** or **Ctrl+Minus** to the active
application.

The first run may feel sensitive; keep your hand within the camera view and
use small movements.


## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md) for contributor guidelines and the [open task backlog](https://github.com/The-DivyamAgarwal/wayland-air-mouse/issues).

## License

This project is dual licensed under the MIT License and the GNU General Public License v3.0. You may choose either license. See [LICENSE-MIT](LICENSE-MIT) and [LICENSE-GPL](LICENSE-GPL) for the full texts.

