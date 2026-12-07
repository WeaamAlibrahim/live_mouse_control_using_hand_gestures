# Hand Gesture Controller

Control your computer with your hand through a webcam. Move the mouse with your index finger, click, scroll, take screenshots, trigger keyboard shortcuts and media keys, and **create your own gestures** from a desktop app, with no extra hardware.

Built with **MediaPipe** (hand landmark detection), **OpenCV** (camera), **PyAutoGUI / pynput** (mouse and keyboard control) and a **Tkinter** interface.

<!-- Add a screenshot or a short GIF of the app in action here, for example: ![Demo](docs/demo.gif) -->

## Features

- **Real-time hand tracking:** detects the 21 hand landmarks from the webcam and works out which fingers are up or down.
- **Mouse control:** move the cursor with your index fingertip, left click, right click and double click with simple finger poses.
- **25 built-in commands** in four groups: mouse (clicks, scrolling), system (screenshot), keyboard shortcuts (copy, paste, undo, save, switch window, ...) and media keys (volume, play/pause, next/previous track).
- **Gesture editor:** change the finger positions of any gesture, or create new gestures and map them to any command, from the app.
- **Conflict protection:** the app refuses a new gesture whose finger positions are already used by another gesture.
- **"Don't care" fingers:** every finger can be required to be up, down, or ignored, which makes gestures easier to perform.
- **Saved configuration:** your custom gestures are stored in `gestures.json` and loaded the next time you start.
- **Robust camera loop:** runs on a background thread, applies a cooldown to avoid repeated triggers, and a failed command or a bad frame never crashes the app.

## How it works

```
Webcam frame ─► flip (mirror) ─► MediaPipe Hands ─► 21 landmarks
      ─► finger states (thumb close? index/middle/ring/pinky up?)
      ─► first gesture whose conditions match ─► execute its command
```

**1. Landmarks.** MediaPipe returns 21 (x, y) points for the hand, normalised to the frame size (0 to 1).

**2. Finger states** (`finger_states` in `app_ui.py`, geometry helpers in `util.py`):

| Finger | Rule |
|---|---|
| Index, middle, ring, pinky | **Up** if the angle at the middle joint (between the knuckle and the fingertip) is greater than 90 degrees. A straight finger is close to 180 degrees, a curled one is much smaller. |
| Thumb | **Close** if the thumb tip is nearer to the base of the index finger than 5% of the frame size. |

**3. Gesture matching.** Each gesture is a set of conditions per finger: `true`, `false` or `null` ("don't care"). The gestures are checked in order and the first one whose conditions all match runs its command.

**4. Execution.** Moving the mouse runs on every frame. All other commands have a **0.6 second cooldown** so that holding a pose does not fire the command many times per second.

## Default gestures

Ring and pinky are "don't care" in every default gesture.

| Gesture | Thumb | Index | Middle | Action |
|---|---|---|---|---|
| Move Mouse | close | up | any | Cursor follows your index fingertip |
| Left Click | far | down | up | Left click |
| Right Click | far | up | down | Right click |
| Double Click | far | down | down | Double click |
| Screenshot | close | down | down | Saves `my_screenshot_<number>.png` in the working directory |

## Available commands

| Group | Commands |
|---|---|
| Mouse | Left click, right click, double click, scroll up, scroll down |
| System | Screenshot, move mouse |
| Keyboard | Ctrl+C, Ctrl+V, Ctrl+Z, Ctrl+Y, Ctrl+S, Ctrl+A, Ctrl+X, Ctrl+W, Ctrl+T, Alt+Tab, Alt+F4, Win+D |
| Media | Volume up, volume down, mute/unmute, play/pause, next track, previous track |

## Getting started

### Requirements

- Python 3.9 to 3.12 recommended (MediaPipe does not always support the newest Python releases)
- A webcam
- Tkinter, which is included with the standard Python installers on Windows and macOS. On Linux install it with `sudo apt install python3-tk`.

### Install

```bash
# 1. Get the code
git clone https://github.com/WeaamAlibrahim/live_mouse_control_using_hand_gestures.git
cd live_mouse_control_using_hand_gestures

# 2. (Recommended) create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Run

```bash
python app_ui.py
```

## Using the app

1. Click **Start**. The status dot turns green and a camera window opens.
2. Show one hand to the camera and use the gestures listed in the **Gesture Manual** on the main window.
3. Click **Stop**, or press **Q** inside the camera window, to turn the camera off.

**Edit a gesture:** click *Edit Gesture*, select a gesture, then choose a position (up/down, close/far, or don't care) for each finger and save.

**Create a gesture:** click *New Gesture*, then (1) name it, (2) define the finger positions, and (3) pick a command from the searchable list. Custom gestures can be removed again from their card in the manual.

### The `gestures.json` file

Custom settings are saved next to the script. You can also edit the file by hand:

```json
{
  "gestures": [
    {
      "id": "custom_1a2b3c4d",
      "name": "Volume Up",
      "builtin": false,
      "conditions": {
        "thumb_close": false,
        "index_up": true,
        "middle_up": true,
        "ring_up": false,
        "pinky_up": false
      },
      "command": "vol_up"
    }
  ]
}
```

In `conditions`, `true` means the finger must be up (for the thumb: close), `false` means down (far), and `null` means "don't care". Delete the file to go back to the default gestures.

## Project structure

```
live_mouse_control_using_hand_gestures/
├── app_ui.py          # Tkinter app, camera loop, gesture logic and command execution
├── util.py            # angle and distance helpers for the landmarks
├── gestures.json      # created automatically when you edit or create a gesture
├── requirements.txt
└── README.md
```

## Tuning

These values are in `app_ui.py` and can be changed to suit your camera and hand:

| What | Where | Default |
|---|---|---|
| "Finger up" angle | `finger_states` | 90 degrees |
| "Thumb close" distance | `finger_states` | 50 (on a 0 to 1000 scale, i.e. 5% of the frame) |
| Cooldown between commands | `_run_camera`, `COOLDOWN` | 0.6 s |
| Detection / tracking confidence | `mpHands.Hands(...)` | 0.7 |
| Camera | `cv2.VideoCapture(0)` | first camera |
| Cursor mapping | `_do_execute`, `move_mouse` | x covers the screen width, y covers the upper half of the screen height |

## Troubleshooting

- **The camera window does not open:** close other apps that use the webcam. The app uses the first camera (index 0).
- **`module 'mediapipe' has no attribute 'solutions'`:** the app uses MediaPipe's classic `mp.solutions.hands` interface. Install an older 0.10.x release of MediaPipe.
- **Nothing happens on macOS:** allow your terminal or editor to use the **Camera** and **Accessibility** features in System Settings, Privacy & Security.
- **Gestures are detected badly:** use good, even lighting, keep your whole hand inside the frame, and keep a plain background if possible.

## Limitations

- Only one hand is tracked at a time.
- Finger detection uses fixed thresholds, so very different hand sizes or camera angles may need tuning.
- Gestures are checked in order and the first match wins. The conflict check only blocks gestures with *identical* conditions, so a gesture with many "don't care" fingers can still hide a more specific gesture that comes after it.
- The keyboard shortcut commands use Windows-style keys (Ctrl, Alt, Win); on macOS they would need Cmd instead.
- Some commands (for example Alt+F4 and Ctrl+W) close windows, so use them carefully.

## Ideas for improvement

- Smooth the cursor movement (for example with a moving average) to reduce jitter.
- Map the full camera area to the full screen, with a margin so the edges are easy to reach.
- Add a drag-and-drop gesture and swipe gestures that use hand movement over time.
- Replace the hand-written finger rules with a small **machine learning classifier trained on the landmark coordinates**, so users can record examples of their own gestures.
- Add a calibration screen for the thresholds, and OS-specific key maps for Windows, macOS and Linux.

## Tech stack

Python, MediaPipe, OpenCV, PyAutoGUI, pynput, NumPy, Tkinter