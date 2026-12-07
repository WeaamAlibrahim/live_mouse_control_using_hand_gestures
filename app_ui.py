import tkinter as tk
from tkinter import font as tkfont, messagebox
import threading
import json
import os
import cv2
import mediapipe as mp
import pyautogui
import random
import util
from pynput.mouse import Button, Controller
from pynput.keyboard import Controller as KeyboardController

# ─────────────────────────────────────────────────────────────────
#  Constants & paths
# ─────────────────────────────────────────────────────────────────
GESTURES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gestures.json")

DEFAULT_GESTURES = [
    {
        "id": "move_mouse",
        "name": "Move Mouse",
        "builtin": True,
        "conditions": {
            "thumb_close": True,
            "index_up":    True,
            "middle_up":   None,
            "ring_up":     None,
            "pinky_up":    None,
        },
        "command": "move_mouse",
    },
    {
        "id": "left_click",
        "name": "Left Click",
        "builtin": True,
        "conditions": {
            "thumb_close": False,
            "index_up":    False,
            "middle_up":   True,
            "ring_up":     None,
            "pinky_up":    None,
        },
        "command": "left_click",
    },
    {
        "id": "right_click",
        "name": "Right Click",
        "builtin": True,
        "conditions": {
            "thumb_close": False,
            "index_up":    True,
            "middle_up":   False,
            "ring_up":     None,
            "pinky_up":    None,
        },
        "command": "right_click",
    },
    {
        "id": "double_click",
        "name": "Double Click",
        "builtin": True,
        "conditions": {
            "thumb_close": False,
            "index_up":    False,
            "middle_up":   False,
            "ring_up":     None,
            "pinky_up":    None,
        },
        "command": "double_click",
    },
    {
        "id": "screenshot",
        "name": "Screenshot",
        "builtin": True,
        "conditions": {
            "thumb_close": True,
            "index_up":    False,
            "middle_up":   False,
            "ring_up":     None,
            "pinky_up":    None,
        },
        "command": "screenshot",
    },
]

# Full command catalogue
AVAILABLE_COMMANDS = [
    # Mouse
    ("left_click",   "Mouse",    "Left Click"),
    ("right_click",  "Mouse",    "Right Click"),
    ("double_click", "Mouse",    "Double Click"),
    ("scroll_up",    "Mouse",    "Scroll Up"),
    ("scroll_down",  "Mouse",    "Scroll Down"),
    # System
    ("screenshot",   "System",   "Screenshot"),
    ("move_mouse",   "System",   "Move Mouse"),
    # Keyboard
    ("ctrl_c",       "Keyboard", "Copy  (Ctrl+C)"),
    ("ctrl_v",       "Keyboard", "Paste  (Ctrl+V)"),
    ("ctrl_z",       "Keyboard", "Undo  (Ctrl+Z)"),
    ("ctrl_y",       "Keyboard", "Redo  (Ctrl+Y)"),
    ("ctrl_s",       "Keyboard", "Save  (Ctrl+S)"),
    ("ctrl_a",       "Keyboard", "Select All  (Ctrl+A)"),
    ("ctrl_x",       "Keyboard", "Cut  (Ctrl+X)"),
    ("ctrl_w",       "Keyboard", "Close Tab  (Ctrl+W)"),
    ("ctrl_t",       "Keyboard", "New Tab  (Ctrl+T)"),
    ("alt_tab",      "Keyboard", "Switch Window  (Alt+Tab)"),
    ("alt_f4",       "Keyboard", "Close Window  (Alt+F4)"),
    ("win_d",        "Keyboard", "Show Desktop  (Win+D)"),
    # Media
    ("vol_up",       "Media",    "Volume Up"),
    ("vol_down",     "Media",    "Volume Down"),
    ("vol_mute",     "Media",    "Mute / Unmute"),
    ("media_play",   "Media",    "Play / Pause"),
    ("media_next",   "Media",    "Next Track"),
    ("media_prev",   "Media",    "Previous Track"),
]

COMMAND_LABEL = {c[0]: c[2] for c in AVAILABLE_COMMANDS}


# ─────────────────────────────────────────────────────────────────
#  Gesture config I/O
# ─────────────────────────────────────────────────────────────────
def load_gestures():
    if os.path.exists(GESTURES_FILE):
        try:
            with open(GESTURES_FILE, "r") as f:
                data = json.load(f)
                return data.get("gestures", [dict(g) for g in DEFAULT_GESTURES])
        except Exception:
            pass
    return [dict(g) for g in DEFAULT_GESTURES]


def save_gestures(gestures):
    with open(GESTURES_FILE, "w") as f:
        json.dump({"gestures": gestures}, f, indent=2)


# ─────────────────────────────────────────────────────────────────
#  Finger state helpers
# ─────────────────────────────────────────────────────────────────
FINGER_KEYS   = ["thumb_close", "index_up", "middle_up", "ring_up", "pinky_up"]
FINGER_LABELS = ["Thumb",       "Index",    "Middle",    "Ring",    "Pinky"]


def finger_states(landmark_list):
    thumb_close = util.get_distance([landmark_list[4], landmark_list[5]]) < 50
    index_up    = util.get_angle(landmark_list[5],  landmark_list[6],  landmark_list[8])  > 90
    middle_up   = util.get_angle(landmark_list[9],  landmark_list[10], landmark_list[12]) > 90
    ring_up     = util.get_angle(landmark_list[13], landmark_list[14], landmark_list[16]) > 90
    pinky_up    = util.get_angle(landmark_list[17], landmark_list[18], landmark_list[20]) > 90
    return {
        "thumb_close": thumb_close,
        "index_up":    index_up,
        "middle_up":   middle_up,
        "ring_up":     ring_up,
        "pinky_up":    pinky_up,
    }


def conditions_match(states, conditions):
    for key, required in conditions.items():
        if required is None:
            continue
        if states.get(key) != required:
            return False
    return True


def conditions_fingerprint(conditions):
    return tuple(
        (k, conditions.get(k)) for k in FINGER_KEYS
    )


# ─────────────────────────────────────────────────────────────────
#  Command executor
# ─────────────────────────────────────────────────────────────────
_mouse_ctrl = Controller()


def execute_command(command, frame, index_tip, sw, sh):
    try:
        _do_execute(command, frame, index_tip, sw, sh)
    except Exception:
        pass  # never let a failed command crash the camera thread


def _do_execute(command, frame, index_tip, sw, sh):
    label_args = (frame, (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1)
    if command == "move_mouse":
        if index_tip is not None:
            pyautogui.moveTo(int(index_tip.x * sw), int(index_tip.y / 2 * sh))
    elif command == "left_click":
        _mouse_ctrl.press(Button.left); _mouse_ctrl.release(Button.left)
        cv2.putText(frame, "Left Click",   *label_args, (0, 255, 0), 2)
    elif command == "right_click":
        _mouse_ctrl.press(Button.right); _mouse_ctrl.release(Button.right)
        cv2.putText(frame, "Right Click",  *label_args, (0, 0, 255), 2)
    elif command == "double_click":
        pyautogui.doubleClick()
        cv2.putText(frame, "Double Click", *label_args, (255, 255, 0), 2)
    elif command == "screenshot":
        im = pyautogui.screenshot()
        im.save(f"my_screenshot_{random.randint(1,1000)}.png")
        cv2.putText(frame, "Screenshot",   *label_args, (255, 255, 0), 2)
    elif command == "scroll_up":
        pyautogui.scroll(3)
        cv2.putText(frame, "Scroll Up",    *label_args, (200, 200, 255), 2)
    elif command == "scroll_down":
        pyautogui.scroll(-3)
        cv2.putText(frame, "Scroll Down",  *label_args, (200, 200, 255), 2)
    elif command == "ctrl_c":
        pyautogui.hotkey("ctrl", "c")
        cv2.putText(frame, "Copy",         *label_args, (255, 200, 50), 2)
    elif command == "ctrl_v":
        pyautogui.hotkey("ctrl", "v")
        cv2.putText(frame, "Paste",        *label_args, (255, 200, 50), 2)
    elif command == "ctrl_z":
        pyautogui.hotkey("ctrl", "z")
        cv2.putText(frame, "Undo",         *label_args, (255, 200, 50), 2)
    elif command == "ctrl_y":
        pyautogui.hotkey("ctrl", "y")
        cv2.putText(frame, "Redo",         *label_args, (255, 200, 50), 2)
    elif command == "ctrl_s":
        pyautogui.hotkey("ctrl", "s")
        cv2.putText(frame, "Save",         *label_args, (255, 200, 50), 2)
    elif command == "ctrl_a":
        pyautogui.hotkey("ctrl", "a")
        cv2.putText(frame, "Select All",   *label_args, (255, 200, 50), 2)
    elif command == "ctrl_x":
        pyautogui.hotkey("ctrl", "x")
        cv2.putText(frame, "Cut",          *label_args, (255, 200, 50), 2)
    elif command in ("ctrl_w", "ctrl_t", "alt_tab", "alt_f4", "win_d"):
        key_map = {
            "ctrl_w":  ("ctrl", "w"),
            "ctrl_t":  ("ctrl", "t"),
            "alt_tab": ("alt",  "tab"),
            "alt_f4":  ("alt",  "f4"),
            "win_d":   ("win",  "d"),
        }
        pyautogui.hotkey(*key_map[command])
    elif command == "vol_up":
        pyautogui.press("volumeup")
        cv2.putText(frame, "Vol Up",       *label_args, (100, 255, 200), 2)
    elif command == "vol_down":
        pyautogui.press("volumedown")
        cv2.putText(frame, "Vol Down",     *label_args, (100, 255, 200), 2)
    elif command == "vol_mute":
        pyautogui.press("volumemute")
        cv2.putText(frame, "Mute",         *label_args, (100, 255, 200), 2)
    elif command == "media_play":
        pyautogui.press("playpause")
    elif command == "media_next":
        pyautogui.press("nexttrack")
    elif command == "media_prev":
        pyautogui.press("prevtrack")


# ─────────────────────────────────────────────────────────────────
#  Camera engine
# ─────────────────────────────────────────────────────────────────
_running = False
_thread  = None
screen_width, screen_height = pyautogui.size()

mpHands = mp.solutions.hands
hands   = mpHands.Hands(
    static_image_mode=False,
    model_complexity=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7,
    max_num_hands=1,
)


def _run_camera(status_callback, get_gestures_fn):
    import time
    global _running
    draw = mp.solutions.drawing_utils
    cap  = cv2.VideoCapture(0)

    # Cooldown: non-mouse commands fire at most once per interval (seconds)
    COOLDOWN       = 0.6
    _last_fired    = 0.0

    try:
        while _running and cap.isOpened():
            try:
                ret, frame = cap.read()
                if not ret:
                    break
                frame     = cv2.flip(frame, 1)
                frameRGB  = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                processed = hands.process(frameRGB)

                landmark_list    = []
                index_finger_tip = None

                if processed.multi_hand_landmarks:
                    hand_landmarks = processed.multi_hand_landmarks[0]
                    draw.draw_landmarks(frame, hand_landmarks, mpHands.HAND_CONNECTIONS)
                    for lm in hand_landmarks.landmark:
                        landmark_list.append((lm.x, lm.y))
                    index_finger_tip = processed.multi_hand_landmarks[0].landmark[
                        mpHands.HandLandmark.INDEX_FINGER_TIP
                    ]

                if len(landmark_list) >= 21:
                    now      = time.time()
                    states   = finger_states(landmark_list)
                    gestures = get_gestures_fn()

                    for g in gestures:
                        if conditions_match(states, g["conditions"]):
                            if g["command"] == "move_mouse":
                                # Mouse movement runs every frame, no cooldown
                                execute_command("move_mouse", frame, index_finger_tip,
                                                screen_width, screen_height)
                            elif now - _last_fired >= COOLDOWN:
                                execute_command(g["command"], frame, index_finger_tip,
                                                screen_width, screen_height)
                                _last_fired = now
                            break

                cv2.imshow("Hand Gesture Controller", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            except Exception:
                # A single bad frame must never stop the camera loop
                continue

    finally:
        cap.release()
        cv2.destroyAllWindows()
        _running = False
        status_callback("stopped")


def start_engine(status_callback, get_gestures_fn):
    global _running, _thread
    if not _running:
        _running = True
        _thread  = threading.Thread(
            target=_run_camera,
            args=(status_callback, get_gestures_fn),
            daemon=True,
        )
        _thread.start()


def stop_engine():
    global _running
    _running = False


# ─────────────────────────────────────────────────────────────────
#  Colour tokens & font helper
# ─────────────────────────────────────────────────────────────────
BG                   = "#EAF3FB"
SURFACE              = "#F5FAFF"
HEADER_BG            = "#1B4F8A"
BORDER               = "#B8D4EE"
TEXT                 = "#0D2D4F"
MUTED                = "#5B7FA6"
ACCENT               = "#1A6BBF"
GREEN_DOT            = "#2E8B57"
RED_DOT              = "#C0392B"

BTN_PRIMARY_BG       = "#1A6BBF"
BTN_PRIMARY_FG       = "#FFFFFF"
BTN_PRIMARY_ACTIVE   = "#155BA0"

BTN_SECONDARY_BG     = "#D0E8F7"
BTN_SECONDARY_FG     = "#1B3A5C"
BTN_SECONDARY_ACTIVE = "#B8D4EE"

BTN_DANGER_BG        = "#F0D8D8"
BTN_DANGER_FG        = "#8B1A1A"
BTN_DANGER_ACTIVE    = "#DEC0C0"

STRIP_COLORS = [
    "#1A6BBF", "#2196C9", "#5BA4D4", "#89C4E1",
    "#4A90C4", "#1565A0", "#3A8FC9", "#6AB4DC",
]


def _f(size, weight="normal", slant="roman"):
    return tkfont.Font(
        family="Palatino Linotype",
        size=size, weight=weight, slant=slant,
    )


# ─────────────────────────────────────────────────────────────────
#  Shared finger-position selector widget
# ─────────────────────────────────────────────────────────────────
def _options_for(key):
    if key == "thumb_close":
        return ["Close (to index)", "Far (from index)", "Don't Care"]
    return ["Up / Extended", "Down / Curled", "Don't Care"]


def _val_to_str(key, val):
    if key == "thumb_close":
        if val is True:  return "Close (to index)"
        if val is False: return "Far (from index)"
        return "Don't Care"
    else:
        if val is True:  return "Up / Extended"
        if val is False: return "Down / Curled"
        return "Don't Care"


def _str_to_val(key, s):
    if key == "thumb_close":
        if s == "Close (to index)": return True
        if s == "Far (from index)": return False
        return None
    else:
        if s == "Up / Extended": return True
        if s == "Down / Curled": return False
        return None


class GestureSelector(tk.Frame):
    """Reusable finger-position selector used by both Edit and Create dialogs."""

    def __init__(self, parent, initial_conditions=None, **kwargs):
        super().__init__(parent, bg=SURFACE, **kwargs)
        self._vars = {}
        self._build(initial_conditions or {})

    def _build(self, initial):
        tk.Label(
            self,
            text="Define Finger Positions",
            bg=SURFACE, fg=TEXT,
            font=_f(10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        # Column headers
        for col, hdr in enumerate(["Finger", "Position"]):
            tk.Label(
                self,
                text=hdr,
                bg=SURFACE, fg=MUTED,
                font=_f(8, slant="italic"),
            ).grid(row=1, column=col, padx=(0, 16), sticky="w")

        for row_i, (key, label) in enumerate(zip(FINGER_KEYS, FINGER_LABELS), start=2):
            # Finger name
            tk.Label(
                self,
                text=label,
                bg=SURFACE, fg=TEXT,
                font=_f(10),
                width=7,
                anchor="w",
            ).grid(row=row_i, column=0, padx=(0, 16), pady=5, sticky="w")

            # Radio buttons for position
            options     = _options_for(key)
            current_str = _val_to_str(key, initial.get(key))
            var         = tk.StringVar(value=current_str)
            self._vars[key] = var

            btn_frame = tk.Frame(self, bg=SURFACE)
            btn_frame.grid(row=row_i, column=1, sticky="w", pady=5)

            for opt in options:
                tk.Radiobutton(
                    btn_frame,
                    text=opt,
                    variable=var,
                    value=opt,
                    bg=SURFACE, fg=TEXT,
                    selectcolor=HEADER_BG,
                    activebackground=SURFACE,
                    font=_f(9),
                ).pack(side="left", padx=(0, 18))

    def get_conditions(self):
        return {key: _str_to_val(key, self._vars[key].get()) for key in FINGER_KEYS}


# ─────────────────────────────────────────────────────────────────
#  Edit Gesture Dialog
# ─────────────────────────────────────────────────────────────────
class EditGestureDialog(tk.Toplevel):

    def __init__(self, parent, gestures, on_save):
        super().__init__(parent)
        self.title("Edit Existing Gesture")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self._gestures    = gestures
        self._on_save     = on_save
        self._selected_id = tk.StringVar()
        self._selector    = None
        self._build()
        self.geometry("+%d+%d" % (parent.winfo_x() + 60, parent.winfo_y() + 60))

    def _build(self):
        # Header
        hdr = tk.Frame(self, bg=HEADER_BG)
        hdr.pack(fill="x")
        tk.Label(
            hdr, text="Edit Existing Gesture",
            bg=HEADER_BG, fg="#FFFFFF",
            font=_f(13, "bold"),
        ).pack(anchor="w", padx=24, pady=14)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", padx=28, pady=20)

        # ── Step 1: pick gesture ────────────────────────────────
        tk.Label(
            body, text="Step 1 — Select the gesture you want to modify",
            bg=BG, fg=ACCENT, font=_f(10, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        pick_frame = tk.Frame(body, bg=BG)
        pick_frame.pack(fill="x", pady=(0, 4))

        for g in self._gestures:
            tk.Radiobutton(
                pick_frame,
                text=g["name"],
                variable=self._selected_id,
                value=g["id"],
                bg=BG, fg=TEXT,
                selectcolor=HEADER_BG,
                activebackground=BG,
                font=_f(10),
                command=self._on_gesture_selected,
            ).pack(side="left", padx=(0, 22))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(12, 16))

        # ── Step 2: redefine positions ──────────────────────────
        tk.Label(
            body, text="Step 2 — Redefine the finger positions for this gesture",
            bg=BG, fg=ACCENT, font=_f(10, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        self._selector_frame = tk.Frame(
            body, bg=SURFACE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self._selector_frame.pack(fill="x")

        tk.Label(
            self._selector_frame,
            text="Select a gesture above to configure its finger positions.",
            bg=SURFACE, fg=MUTED,
            font=_f(9, slant="italic"),
        ).pack(padx=16, pady=20, anchor="w")

        # Warning label
        self._warn_var = tk.StringVar()
        tk.Label(
            body,
            textvariable=self._warn_var,
            bg=BG, fg="#C0392B",
            font=_f(9, slant="italic"),
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

        # Buttons
        btn_row = tk.Frame(body, bg=BG)
        btn_row.pack(fill="x", pady=(16, 0))

        tk.Button(
            btn_row, text="Cancel",
            font=_f(10),
            bg=BTN_SECONDARY_BG, fg=BTN_SECONDARY_FG,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            btn_row, text="Save Changes",
            font=_f(10, "bold"),
            bg=BTN_PRIMARY_BG, fg=BTN_PRIMARY_FG,
            activebackground=BTN_PRIMARY_ACTIVE,
            relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
            command=self._save,
        ).pack(side="right")

    def _on_gesture_selected(self):
        gid = self._selected_id.get()
        g   = next((x for x in self._gestures if x["id"] == gid), None)
        if not g:
            return
        for w in self._selector_frame.winfo_children():
            w.destroy()
        self._selector = GestureSelector(
            self._selector_frame,
            initial_conditions=g["conditions"],
        )
        self._selector.pack(padx=16, pady=12, anchor="w")
        self._warn_var.set("")

    def _save(self):
        gid = self._selected_id.get()
        if not gid:
            messagebox.showwarning("No Selection",
                                   "Please select a gesture to edit.", parent=self)
            return
        if self._selector is None:
            messagebox.showwarning("No Changes",
                                   "Please configure the finger positions.", parent=self)
            return

        new_conditions = self._selector.get_conditions()
        new_fp         = conditions_fingerprint(new_conditions)

        # Collision check — skip the gesture being edited and move_mouse
        for g in self._gestures:
            if g["id"] == gid or g["command"] == "move_mouse":
                continue
            if conditions_fingerprint(g["conditions"]) == new_fp:
                self._warn_var.set(
                    f"⚠  These positions are already used by \"{g['name']}\". "
                    "Please choose a different combination."
                )
                return

        for g in self._gestures:
            if g["id"] == gid:
                g["conditions"] = new_conditions
                break

        save_gestures(self._gestures)
        self._on_save()
        self.destroy()


# ─────────────────────────────────────────────────────────────────
#  Create New Gesture Dialog
# ─────────────────────────────────────────────────────────────────
class CreateGestureDialog(tk.Toplevel):

    def __init__(self, parent, gestures, on_save):
        super().__init__(parent)
        self.title("Create New Gesture")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self._gestures      = gestures
        self._on_save       = on_save
        self._cmd_var       = tk.StringVar()
        self._search_var    = tk.StringVar()
        self._filtered_cmds = list(AVAILABLE_COMMANDS)
        self._build()
        self.geometry("+%d+%d" % (parent.winfo_x() + 60, parent.winfo_y() + 60))

    def _build(self):
        # Header
        hdr = tk.Frame(self, bg=HEADER_BG)
        hdr.pack(fill="x")
        tk.Label(
            hdr, text="Create New Gesture",
            bg=HEADER_BG, fg="#FFFFFF",
            font=_f(13, "bold"),
        ).pack(anchor="w", padx=24, pady=14)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", padx=28, pady=20)

        # ── Step 1: name ─────────────────────────────────────────
        tk.Label(
            body, text="Step 1 — Name your gesture",
            bg=BG, fg=ACCENT, font=_f(10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self._name_var = tk.StringVar()
        name_entry = tk.Entry(
            body,
            textvariable=self._name_var,
            font=_f(10),
            bg=SURFACE, fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            width=34,
        )
        name_entry.pack(anchor="w", ipady=5, pady=(0, 16))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(0, 16))

        # ── Step 2: finger positions ──────────────────────────────
        tk.Label(
            body, text="Step 2 — Define the finger positions",
            bg=BG, fg=ACCENT, font=_f(10, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        sel_outer = tk.Frame(
            body, bg=SURFACE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        sel_outer.pack(fill="x")

        self._selector = GestureSelector(sel_outer)
        self._selector.pack(padx=16, pady=12, anchor="w")

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(14, 16))

        # ── Step 3: pick command ──────────────────────────────────
        tk.Label(
            body, text="Step 3 — Choose a command to execute",
            bg=BG, fg=ACCENT, font=_f(10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        # Search row
        search_row = tk.Frame(body, bg=BG)
        search_row.pack(fill="x", pady=(0, 6))

        tk.Label(
            search_row, text="Search:",
            bg=BG, fg=MUTED, font=_f(9),
        ).pack(side="left", padx=(0, 8))

        self._search_var.trace_add("write", self._filter_commands)
        tk.Entry(
            search_row,
            textvariable=self._search_var,
            font=_f(9),
            bg=SURFACE, fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            width=28,
        ).pack(side="left", ipady=4)

        # Scrollable list
        list_outer = tk.Frame(
            body, bg=SURFACE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        list_outer.pack(fill="x", pady=(0, 4))

        self._canvas = tk.Canvas(
            list_outer, bg=SURFACE, height=160, highlightthickness=0,
        )
        scrollbar = tk.Scrollbar(
            list_outer, orient="vertical", command=self._canvas.yview,
        )
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._cmd_list_frame  = tk.Frame(self._canvas, bg=SURFACE)
        self._cmd_list_window = self._canvas.create_window(
            (0, 0), window=self._cmd_list_frame, anchor="nw",
        )
        self._cmd_list_frame.bind(
            "<Configure>",
            lambda e: self._canvas.configure(
                scrollregion=self._canvas.bbox("all")
            ),
        )
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfig(
                self._cmd_list_window, width=e.width
            ),
        )

        self._populate_commands()

        # Warning label
        self._warn_var = tk.StringVar()
        tk.Label(
            body,
            textvariable=self._warn_var,
            bg=BG, fg="#C0392B",
            font=_f(9, slant="italic"),
            anchor="w",
        ).pack(fill="x", pady=(6, 0))

        # Buttons
        btn_row = tk.Frame(body, bg=BG)
        btn_row.pack(fill="x", pady=(16, 0))

        tk.Button(
            btn_row, text="Cancel",
            font=_f(10),
            bg=BTN_SECONDARY_BG, fg=BTN_SECONDARY_FG,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            btn_row, text="Create Gesture",
            font=_f(10, "bold"),
            bg=BTN_PRIMARY_BG, fg=BTN_PRIMARY_FG,
            activebackground=BTN_PRIMARY_ACTIVE,
            relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
            command=self._save,
        ).pack(side="right")

    def _populate_commands(self):
        for w in self._cmd_list_frame.winfo_children():
            w.destroy()

        current_category = None
        for cmd_id, category, label in self._filtered_cmds:
            if category != current_category:
                current_category = category
                tk.Label(
                    self._cmd_list_frame,
                    text=f"  {category}",
                    bg=HEADER_BG, fg="#A8C8E8",
                    font=_f(8, "bold"),
                    anchor="w",
                ).pack(fill="x", pady=(4, 0))

            tk.Radiobutton(
                self._cmd_list_frame,
                text=f"  {label}",
                variable=self._cmd_var,
                value=cmd_id,
                bg=SURFACE, fg=TEXT,
                selectcolor=HEADER_BG,
                activebackground=SURFACE,
                font=_f(9),
                anchor="w",
            ).pack(fill="x", padx=12, pady=2)

    def _filter_commands(self, *_):
        q = self._search_var.get().lower().strip()
        self._filtered_cmds = [
            c for c in AVAILABLE_COMMANDS
            if not q or q in c[2].lower() or q in c[1].lower()
        ]
        self._populate_commands()

    def _save(self):
        name = self._name_var.get().strip()
        if not name:
            messagebox.showwarning("Missing Name",
                                   "Please give your gesture a name.", parent=self)
            return

        cmd = self._cmd_var.get()
        if not cmd:
            messagebox.showwarning("No Command",
                                   "Please select a command to map.", parent=self)
            return

        conditions = self._selector.get_conditions()
        new_fp     = conditions_fingerprint(conditions)

        # Collision check
        for g in self._gestures:
            if g["command"] == "move_mouse":
                continue
            if conditions_fingerprint(g["conditions"]) == new_fp:
                self._warn_var.set(
                    f"⚠  These positions are already used by \"{g['name']}\". "
                    "Please choose a different combination."
                )
                return

        import uuid
        self._gestures.append({
            "id":         "custom_" + uuid.uuid4().hex[:8],
            "name":       name,
            "builtin":    False,
            "conditions": conditions,
            "command":    cmd,
        })
        save_gestures(self._gestures)
        self._on_save()
        self.destroy()


# ─────────────────────────────────────────────────────────────────
#  Main application window
# ─────────────────────────────────────────────────────────────────
class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Hand Gesture Controller")
        self.configure(bg=BG)
        self.resizable(False, False)
        self._gestures = load_gestures()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _get_gestures(self):
        return self._gestures

    # ── layout entry point ─────────────────────────────────────────
    def _build_ui(self):
        self._build_header()
        self._build_divider()
        self._build_controls()
        self._build_divider()
        self._build_manual()
        self._build_footer()

    # ── header ──────────────────────────────────────────────────────
    def _build_header(self):
        hdr   = tk.Frame(self, bg=HEADER_BG)
        hdr.pack(fill="x")
        inner = tk.Frame(hdr, bg=HEADER_BG)
        inner.pack(anchor="w", padx=32, pady=20)

        tk.Label(
            inner, text="Hand Gesture Controller",
            bg=HEADER_BG, fg="#FFFFFF",
            font=_f(17, "bold"), anchor="w",
        ).pack(anchor="w")

        tk.Label(
            inner,
            text="Camera-based gesture recognition  ·  MediaPipe + OpenCV",
            bg=HEADER_BG, fg="#A8C8E8",
            font=_f(9, slant="italic"), anchor="w",
        ).pack(anchor="w", pady=(3, 0))

    def _build_divider(self):
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

    # ── controls row ────────────────────────────────────────────────
    def _build_controls(self):
        row = tk.Frame(self, bg=BG)
        row.pack(fill="x", padx=32, pady=14)

        # Left: status indicator
        status_grp = tk.Frame(row, bg=BG)
        status_grp.pack(side="left")

        self._dot = tk.Label(
            status_grp, text="●",
            bg=BG, fg=RED_DOT, font=_f(13),
        )
        self._dot.pack(side="left")

        self._status_lbl = tk.Label(
            status_grp,
            text="  Idle — camera is off",
            bg=BG, fg=MUTED, font=_f(10),
        )
        self._status_lbl.pack(side="left")

        # Right: all buttons
        btn_grp = tk.Frame(row, bg=BG)
        btn_grp.pack(side="right")

        tk.Button(
            btn_grp, text="✏   Edit Gesture",
            font=_f(9),
            bg=BTN_SECONDARY_BG, fg=BTN_SECONDARY_FG,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            command=self._open_edit,
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            btn_grp, text="＋   New Gesture",
            font=_f(9),
            bg=BTN_SECONDARY_BG, fg=BTN_SECONDARY_FG,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            command=self._open_create,
        ).pack(side="left", padx=(0, 14))

        # Visual separator before start/stop
        tk.Frame(btn_grp, bg=BORDER, width=1).pack(
            side="left", fill="y", padx=(0, 14),
        )

        self._btn_start = tk.Button(
            btn_grp, text="▶   Start",
            font=_f(10, "bold"),
            bg=BTN_PRIMARY_BG, fg=BTN_PRIMARY_FG,
            activebackground=BTN_PRIMARY_ACTIVE,
            relief="flat", bd=0, padx=20, pady=9, cursor="hand2",
            command=self._start,
        )
        self._btn_start.pack(side="left", padx=(0, 8))

        self._btn_stop = tk.Button(
            btn_grp, text="■   Stop",
            font=_f(10, "bold"),
            bg=BTN_SECONDARY_BG, fg=BTN_SECONDARY_FG,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat", bd=0, padx=20, pady=9,
            cursor="hand2", state="disabled",
            command=self._stop,
        )
        self._btn_stop.pack(side="left")

    # ── gesture manual ───────────────────────────────────────────────
    def _build_manual(self):
        self._manual_container = tk.Frame(self, bg=BG)
        self._manual_container.pack(fill="x")
        self._render_manual()

    def _render_manual(self):
        for w in self._manual_container.winfo_children():
            w.destroy()

        # Section heading
        heading_row = tk.Frame(self._manual_container, bg=BG)
        heading_row.pack(fill="x", padx=32, pady=(18, 8))

        tk.Label(
            heading_row, text="Gesture Manual",
            bg=BG, fg=ACCENT,
            font=_f(11, "bold"), anchor="w",
        ).pack(side="left")

        count = len(self._gestures)
        tk.Label(
            heading_row,
            text=f"{count} gesture{'s' if count != 1 else ''} configured",
            bg=BG, fg=MUTED,
            font=_f(8, slant="italic"), anchor="e",
        ).pack(side="right", pady=(2, 0))

        # Cards
        cards_frame = tk.Frame(self._manual_container, bg=BG)
        cards_frame.pack(fill="x", padx=32, pady=(0, 24))

        for i, g in enumerate(self._gestures):
            self._build_card(cards_frame, g, STRIP_COLORS[i % len(STRIP_COLORS)])

    def _build_card(self, parent, g, strip_color):
        card = tk.Frame(
            parent, bg=SURFACE,
            highlightthickness=1, highlightbackground=BORDER,
        )
        card.pack(fill="x", pady=5)

        # Left accent strip
        strip = tk.Frame(card, bg=strip_color, width=5)
        strip.pack(side="left", fill="y")
        strip.pack_propagate(False)

        # Card body with consistent internal padding
        body = tk.Frame(card, bg=SURFACE)
        body.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        # Top row: gesture name (left) + command label (right)
        top_row = tk.Frame(body, bg=SURFACE)
        top_row.pack(fill="x")

        prefix = "[Custom]  " if not g.get("builtin", True) else ""
        tk.Label(
            top_row,
            text=prefix + g["name"],
            bg=SURFACE, fg=TEXT,
            font=_f(11, "bold"), anchor="w",
        ).pack(side="left")

        # Delete button for custom gestures (right-aligned before command label)
        if not g.get("builtin", True):
            tk.Button(
                top_row, text="✕  Remove",
                font=_f(8),
                bg=BTN_DANGER_BG, fg=BTN_DANGER_FG,
                activebackground=BTN_DANGER_ACTIVE,
                relief="flat", bd=0,
                padx=8, pady=2, cursor="hand2",
                command=lambda gid=g["id"]: self._delete_gesture(gid),
            ).pack(side="right", padx=(8, 0))

        cmd_label = COMMAND_LABEL.get(g["command"], g["command"])
        tk.Label(
            top_row,
            text=f"→  {cmd_label}",
            bg=SURFACE, fg=strip_color,
            font=_f(8, slant="italic"), anchor="e",
        ).pack(side="right", padx=(8, 0))

        # Finger positions summary line
        cond  = g["conditions"]
        parts = []
        for key, label in zip(FINGER_KEYS, FINGER_LABELS):
            val = cond.get(key)
            if val is None:
                continue
            if key == "thumb_close":
                parts.append(f"{label}: {'close' if val else 'far'}")
            else:
                parts.append(f"{label}: {'up' if val else 'down'}")

        summary = "  ·  ".join(parts) if parts else "Any position"
        tk.Label(
            body,
            text=summary,
            bg=SURFACE, fg=MUTED,
            font=_f(9), anchor="w",
        ).pack(fill="x", pady=(6, 0), padx=(2, 0))

    # ── footer ───────────────────────────────────────────────────────
    def _build_footer(self):
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")
        tk.Label(
            self,
            text=(
                "Press  Q  inside the camera window to quit  ·  "
                "Screenshots are saved to the working directory"
            ),
            bg=BG, fg=MUTED,
            font=_f(8, slant="italic"),
            anchor="center",
        ).pack(pady=12)

    # ── dialog launchers ─────────────────────────────────────────────
    def _open_edit(self):
        EditGestureDialog(self, self._gestures, on_save=self._on_gestures_updated)

    def _open_create(self):
        CreateGestureDialog(self, self._gestures, on_save=self._on_gestures_updated)

    def _on_gestures_updated(self):
        self._gestures = load_gestures()
        self._render_manual()

    def _delete_gesture(self, gid):
        if messagebox.askyesno(
            "Delete Gesture",
            "Are you sure you want to delete this gesture?",
            parent=self,
        ):
            self._gestures = [g for g in self._gestures if g["id"] != gid]
            save_gestures(self._gestures)
            self._render_manual()

    # ── engine callbacks ─────────────────────────────────────────────
    def _set_status(self, state):
        self.after(0, lambda: self._apply_status(state))

    def _apply_status(self, state):
        if state == "running":
            self._dot.config(fg=GREEN_DOT)
            self._status_lbl.config(
                text="  Running — camera is active", fg=GREEN_DOT,
            )
            self._btn_start.config(state="disabled")
            self._btn_stop.config(state="normal")
        elif state == "stopped":
            self._dot.config(fg=RED_DOT)
            self._status_lbl.config(
                text="  Idle — camera is off", fg=MUTED,
            )
            self._btn_start.config(state="normal")
            self._btn_stop.config(state="disabled")

    def _start(self):
        self._apply_status("running")
        start_engine(self._set_status, self._get_gestures)

    def _stop(self):
        stop_engine()
        self._apply_status("stopped")

    def _on_close(self):
        stop_engine()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()