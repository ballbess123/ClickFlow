import json
import os
import sys
import threading
import webbrowser
import customtkinter as ctk
from pynput import keyboard, mouse

ctk.set_appearance_mode("Dark")

DONATE_URL = "https://boosty.to/ballbess"

ACCENT_THEMES = {
    "Blue": {
        "button": "#2563eb",
        "hover": "#1d4ed8",
        "border": "#3b82f6",
        "badge": "#60a5fa",
    },
    "Emerald": {
        "button": "#059669",
        "hover": "#047857",
        "border": "#10b981",
        "badge": "#34d399",
    },
    "Violet": {
        "button": "#7c3aed",
        "hover": "#6d28d9",
        "border": "#8b5cf6",
        "badge": "#a78bfa",
    },
    "Amber": {
        "button": "#d97706",
        "hover": "#b45309",
        "border": "#f59e0b",
        "badge": "#fbbf24",
    },
}

STOP_COLORS = {
    "button": "#dc2626",
    "hover": "#b91c1c",
}

HOTKEY_OPTIONS = {
    "F6": keyboard.Key.f6,
    "F7": keyboard.Key.f7,
    "F8": keyboard.Key.f8,
    "F9": keyboard.Key.f9,
}

DEFAULT_SETTINGS = {
    "appearance_mode": "Dark",
    "accent_color": "Blue",
    "hotkey": "F6",
    "action": "Mouse",
    "mouse_button": "Left",
    "key": "",
    "interval_ms": "100",
    "limit": "0",
    "delay_sec": "0",
    "window_width": 760,
    "window_height": 660,
}


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


SETTINGS_FILE = os.path.join(get_app_dir(), "clickflow_settings.json")


def load_settings():
    data = DEFAULT_SETTINGS.copy()
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for k, v in DEFAULT_SETTINGS.items():
                    if k in loaded and type(loaded[k]) is type(v):
                        data[k] = loaded[k]
        except (OSError, json.JSONDecodeError):
            pass

    if data["appearance_mode"] not in ("Dark", "Light", "System"):
        data["appearance_mode"] = "Dark"
    if data["accent_color"] not in ACCENT_THEMES:
        data["accent_color"] = "Blue"
    if data["hotkey"] not in HOTKEY_OPTIONS:
        data["hotkey"] = "F6"

    data["window_width"] = max(580, min(int(data["window_width"]), 3840))
    data["window_height"] = max(520, min(int(data["window_height"]), 2160))
    return data


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


class ClickFlow:

    def __init__(self, root):
        self.root = root
        self.settings = load_settings()

        ctk.set_appearance_mode(self.settings["appearance_mode"])

        win_w = self.settings["window_width"]
        win_h = self.settings["window_height"]

        self.root.title("ClickFlow 3.1")
        self.root.geometry(f"{win_w}x{win_h}")
        self.root.minsize(580, 520)

        self.running = False
        self.stop_event = threading.Event()
        self.worker = None
        self.click_count = 0

        self.current_accent_name = self.settings["accent_color"]
        self.accent = ACCENT_THEMES[self.current_accent_name]
        self.current_hotkey_name = self.settings["hotkey"]
        self.current_hotkey = HOTKEY_OPTIONS[self.current_hotkey_name]

        self.mouse_controller = mouse.Controller()
        self.keyboard_controller = keyboard.Controller()

        self.listener = None
        self.hotkey_down = False
        self.hotkey_lock = threading.Lock()

        self.build_interface()
        self.apply_saved_values()
        self.apply_accent_theme(self.current_accent_name)
        self.change_action(self.action_menu.get())
        self.start_hotkey_listener()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def build_interface(self):
        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(16, 6))

        title_row = ctk.CTkFrame(header, fg_color="transparent")
        title_row.pack(fill="x")

        ctk.CTkLabel(
            title_row,
            text="ClickFlow",
            font=("Arial", 30, "bold")
        ).pack(side="left")

        self.version_badge = ctk.CTkLabel(
            title_row,
            text="  v3.1  ",
            font=("Arial", 12, "bold"),
            corner_radius=8
        )
        self.version_badge.pack(side="left", padx=(10, 0), pady=(8, 0))

        ctk.CTkLabel(
            header,
            text="Resizable automation studio with saved profiles & themes",
            text_color="gray",
            font=("Arial", 12)
        ).pack(anchor="w")

        self.footer_label = ctk.CTkLabel(
            self.root,
            text=f"ClickFlow 3.1  |  Press {self.current_hotkey_name} to start or stop",
            text_color="gray",
            font=("Arial", 11)
        )
        self.footer_label.pack(side="bottom", pady=(0, 8))

        self.tabs = ctk.CTkTabview(self.root, corner_radius=16)
        self.tabs.pack(fill="both", expand=True, padx=24, pady=(4, 8))

        self.tab_main = self.tabs.add("Automation")
        self.tab_settings = self.tabs.add("Appearance & Hotkey")

        self.build_automation_tab(self.tab_main)
        self.build_appearance_tab(self.tab_settings)

    def build_automation_tab(self, parent):
        controls_area = ctk.CTkFrame(parent, fg_color="transparent")
        controls_area.pack(side="bottom", fill="x", padx=6, pady=(6, 4))

        self.start_button = ctk.CTkButton(
            controls_area,
            text=f"START  ({self.current_hotkey_name})",
            height=44,
            font=("Arial", 15, "bold"),
            command=self.toggle
        )
        self.start_button.pack(fill="x", pady=(0, 8))

        bottom_actions = ctk.CTkFrame(controls_area, fg_color="transparent")
        bottom_actions.pack(fill="x")
        bottom_actions.grid_columnconfigure((0, 1), weight=1)
        bottom_actions.grid_columnconfigure(2, weight=0)

        self.reset_button = ctk.CTkButton(
            bottom_actions,
            text="RESET COUNTER",
            height=34,
            fg_color="transparent",
            border_width=1,
            command=self.reset_counter
        )
        self.reset_button.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.save_button = ctk.CTkButton(
            bottom_actions,
            text="SAVE SETTINGS",
            height=34,
            fg_color="transparent",
            border_width=1,
            command=self.save_current_settings
        )
        self.save_button.grid(row=0, column=1, padx=(0, 6), sticky="ew")

        self.donate_button = ctk.CTkButton(
            bottom_actions,
            text="Donate",
            width=84,
            height=34,
            font=("Arial", 12, "bold"),
            fg_color="transparent",
            border_width=1,
            command=lambda: webbrowser.open(DONATE_URL)
        )
        self.donate_button.grid(row=0, column=2, sticky="e")

        monitor_card = ctk.CTkFrame(parent, corner_radius=15, border_width=1)
        monitor_card.pack(fill="both", expand=True, padx=6, pady=(4, 10))

        monitor_inner = ctk.CTkFrame(monitor_card, fg_color="transparent")
        monitor_inner.pack(expand=True)

        self.status = ctk.CTkLabel(
            monitor_inner,
            text="● STOPPED",
            text_color="gray",
            font=("Arial", 14, "bold")
        )
        self.status.pack(pady=(6, 2))

        self.counter = ctk.CTkLabel(
            monitor_inner,
            text="0",
            font=("Arial", 44, "bold")
        )
        self.counter.pack()

        ctk.CTkLabel(
            monitor_inner,
            text="ACTIONS PERFORMED",
            text_color="gray",
            font=("Arial", 11, "bold")
        ).pack(pady=(0, 6))

        settings = ctk.CTkFrame(parent, corner_radius=15)
        settings.pack(fill="x", padx=6, pady=(0, 4))
        settings.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            settings,
            text="ACTION TYPE",
            font=("Arial", 12, "bold")
        ).grid(row=0, column=0, padx=14, pady=(12, 3), sticky="w")

        self.action_menu = ctk.CTkOptionMenu(
            settings,
            values=["Mouse", "Keyboard"],
            command=self.change_action
        )
        self.action_menu.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            settings,
            text="MOUSE BUTTON",
            font=("Arial", 12, "bold")
        ).grid(row=0, column=1, padx=14, pady=(12, 3), sticky="w")

        self.target_menu = ctk.CTkOptionMenu(
            settings,
            values=["Left", "Right", "Middle"]
        )
        self.target_menu.grid(row=1, column=1, padx=14, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            settings,
            text="KEYBOARD KEY",
            font=("Arial", 12, "bold")
        ).grid(row=2, column=0, padx=14, pady=(3, 3), sticky="w")

        self.key_input = ctk.CTkEntry(
            settings,
            placeholder_text="Example: e, space, enter, f1"
        )
        self.key_input.grid(row=3, column=0, padx=14, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            settings,
            text="INTERVAL (MS)",
            font=("Arial", 12, "bold")
        ).grid(row=2, column=1, padx=14, pady=(3, 3), sticky="w")

        self.interval_input = ctk.CTkEntry(settings)
        self.interval_input.grid(row=3, column=1, padx=14, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            settings,
            text="ACTION LIMIT (0 = UNLIMITED)",
            font=("Arial", 12, "bold")
        ).grid(row=4, column=0, padx=14, pady=(3, 3), sticky="w")

        self.limit_input = ctk.CTkEntry(settings)
        self.limit_input.grid(row=5, column=0, padx=14, pady=(0, 14), sticky="ew")

        ctk.CTkLabel(
            settings,
            text="START DELAY (SEC)",
            font=("Arial", 12, "bold")
        ).grid(row=4, column=1, padx=14, pady=(3, 3), sticky="w")

        self.delay_input = ctk.CTkEntry(settings)
        self.delay_input.grid(row=5, column=1, padx=14, pady=(0, 14), sticky="ew")

        self.monitor_card = monitor_card

    def build_appearance_tab(self, parent):
        container = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=2, pady=2)

        theme_card = ctk.CTkFrame(container, corner_radius=15, border_width=1)
        theme_card.pack(fill="x", padx=4, pady=(6, 10))

        ctk.CTkLabel(
            theme_card,
            text="COLOR MODE",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", padx=20, pady=(14, 4))

        ctk.CTkLabel(
            theme_card,
            text="Switch between Dark, Light, or System theme immediately.",
            text_color="gray",
            font=("Arial", 12)
        ).pack(anchor="w", padx=20, pady=(0, 8))

        self.mode_selector = ctk.CTkSegmentedButton(
            theme_card,
            values=["Dark", "Light", "System"],
            command=self.change_appearance_mode
        )
        self.mode_selector.pack(fill="x", padx=20, pady=(0, 16))

        accent_card = ctk.CTkFrame(container, corner_radius=15, border_width=1)
        accent_card.pack(fill="x", padx=4, pady=(0, 10))

        ctk.CTkLabel(
            accent_card,
            text="ACCENT COLOR",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", padx=20, pady=(14, 4))

        ctk.CTkLabel(
            accent_card,
            text="Pick an accent color for buttons, borders, and highlights.",
            text_color="gray",
            font=("Arial", 12)
        ).pack(anchor="w", padx=20, pady=(0, 10))

        swatches_row = ctk.CTkFrame(accent_card, fg_color="transparent")
        swatches_row.pack(fill="x", padx=20, pady=(0, 16))

        self.accent_buttons = {}
        for name, palette in ACCENT_THEMES.items():
            btn = ctk.CTkButton(
                swatches_row,
                text=name,
                height=36,
                fg_color=palette["button"],
                hover_color=palette["hover"],
                command=lambda color_name=name: self.apply_accent_theme(color_name)
            )
            btn.pack(side="left", expand=True, fill="x", padx=4)
            self.accent_buttons[name] = btn

        hotkey_card = ctk.CTkFrame(container, corner_radius=15, border_width=1)
        hotkey_card.pack(fill="x", padx=4, pady=(0, 10))

        ctk.CTkLabel(
            hotkey_card,
            text="GLOBAL HOTKEY",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", padx=20, pady=(14, 4))

        ctk.CTkLabel(
            hotkey_card,
            text="Choose the key that toggles start and stop from anywhere.",
            text_color="gray",
            font=("Arial", 12)
        ).pack(anchor="w", padx=20, pady=(0, 8))

        self.hotkey_selector = ctk.CTkSegmentedButton(
            hotkey_card,
            values=list(HOTKEY_OPTIONS.keys()),
            command=self.change_hotkey
        )
        self.hotkey_selector.pack(fill="x", padx=20, pady=(0, 16))

        self.theme_card = theme_card
        self.accent_card = accent_card
        self.hotkey_card = hotkey_card

    def apply_saved_values(self):
        self.action_menu.set(self.settings["action"])
        self.target_menu.set(self.settings["mouse_button"])
        self.key_input.insert(0, self.settings["key"])
        self.interval_input.insert(0, self.settings["interval_ms"])
        self.limit_input.insert(0, self.settings["limit"])
        self.delay_input.insert(0, self.settings["delay_sec"])
        self.mode_selector.set(self.settings["appearance_mode"])
        self.hotkey_selector.set(self.current_hotkey_name)

    def collect_settings(self):
        self.root.update_idletasks()
        return {
            "appearance_mode": self.mode_selector.get(),
            "accent_color": self.current_accent_name,
            "hotkey": self.current_hotkey_name,
            "action": self.action_menu.get(),
            "mouse_button": self.target_menu.get(),
            "key": self.key_input.get().strip(),
            "interval_ms": self.interval_input.get().strip() or "100",
            "limit": self.limit_input.get().strip() or "0",
            "delay_sec": self.delay_input.get().strip() or "0",
            "window_width": int(self.root.winfo_width()),
            "window_height": int(self.root.winfo_height()),
        }

    def save_current_settings(self):
        save_settings(self.collect_settings())
        self.status.configure(
            text="● SETTINGS SAVED",
            text_color=self.accent["badge"]
        )

    def change_appearance_mode(self, mode):
        ctk.set_appearance_mode(mode)

    def change_hotkey(self, hotkey_name):
        if hotkey_name not in HOTKEY_OPTIONS:
            return
        self.current_hotkey_name = hotkey_name
        self.current_hotkey = HOTKEY_OPTIONS[hotkey_name]
        self.footer_label.configure(
            text=f"ClickFlow 3.1  |  Press {self.current_hotkey_name} to start or stop"
        )
        if not self.running:
            self.start_button.configure(text=f"START  ({self.current_hotkey_name})")
        else:
            self.start_button.configure(text=f"STOP  ({self.current_hotkey_name})")

    def apply_accent_theme(self, color_name):
        if color_name not in ACCENT_THEMES:
            return

        self.current_accent_name = color_name
        self.accent = ACCENT_THEMES[color_name]

        self.monitor_card.configure(border_color=self.accent["border"])
        self.theme_card.configure(border_color=self.accent["border"])
        self.accent_card.configure(border_color=self.accent["border"])
        self.hotkey_card.configure(border_color=self.accent["border"])

        self.version_badge.configure(
            fg_color=self.accent["button"],
            text_color="#ffffff"
        )

        for menu in (self.action_menu, self.target_menu):
            menu.configure(
                fg_color=self.accent["button"],
                button_color=self.accent["hover"],
                button_hover_color=self.accent["border"]
            )

        for seg in (self.mode_selector, self.hotkey_selector):
            seg.configure(
                selected_color=self.accent["button"],
                selected_hover_color=self.accent["hover"]
            )

        for btn in (self.reset_button, self.save_button, self.donate_button):
            btn.configure(
                border_color=self.accent["border"],
                text_color=self.accent["badge"]
            )

        if not self.running:
            self.start_button.configure(
                fg_color=self.accent["button"],
                hover_color=self.accent["hover"]
            )

        for name, btn in self.accent_buttons.items():
            if name == color_name:
                btn.configure(border_width=2, border_color="#ffffff")
            else:
                btn.configure(border_width=0)

    def set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"

        self.action_menu.configure(state=state)
        self.interval_input.configure(state=state)
        self.limit_input.configure(state=state)
        self.delay_input.configure(state=state)
        self.reset_button.configure(state=state)
        self.save_button.configure(state=state)
        self.hotkey_selector.configure(state=state)

        if enabled:
            self.change_action(self.action_menu.get())
        else:
            self.target_menu.configure(state="disabled")
            self.key_input.configure(state="disabled")

    def change_action(self, value):
        if self.running:
            return

        if value == "Mouse":
            self.target_menu.configure(state="normal")
            self.key_input.configure(state="disabled")
        else:
            self.target_menu.configure(state="disabled")
            self.key_input.configure(state="normal")

    def get_keyboard_key(self, value):
        value = value.strip().lower()

        if not value:
            raise ValueError("Enter a keyboard key")

        if len(value) == 1:
            return value

        special_keys = {
            "space": keyboard.Key.space,
            "enter": keyboard.Key.enter,
            "return": keyboard.Key.enter,
            "tab": keyboard.Key.tab,
            "esc": keyboard.Key.esc,
            "escape": keyboard.Key.esc,
            "backspace": keyboard.Key.backspace,
            "delete": keyboard.Key.delete,
            "shift": keyboard.Key.shift,
            "ctrl": keyboard.Key.ctrl,
            "alt": keyboard.Key.alt,
            "up": keyboard.Key.up,
            "down": keyboard.Key.down,
            "left": keyboard.Key.left,
            "right": keyboard.Key.right,
        }

        if value in special_keys:
            return special_keys[value]

        if hasattr(keyboard.Key, value):
            return getattr(keyboard.Key, value)

        raise ValueError("Unknown keyboard key")

    def start_hotkey_listener(self):

        def on_press(key):
            if key == self.current_hotkey:
                with self.hotkey_lock:
                    if self.hotkey_down:
                        return
                    self.hotkey_down = True

                self.root.after(0, self.toggle)

        def on_release(key):
            if key == self.current_hotkey:
                with self.hotkey_lock:
                    self.hotkey_down = False

        self.listener = keyboard.Listener(
            on_press=on_press,
            on_release=on_release
        )
        self.listener.start()

    def toggle(self):
        if self.running:
            self.stop_event.set()
            self.status.configure(
                text="● STOPPING...",
                text_color="orange"
            )
            self.start_button.configure(
                text="STOPPING...",
                state="disabled"
            )
            return

        self.start_worker()

    def start_worker(self):
        try:
            interval_ms = float(self.interval_input.get().strip().replace(",", "."))
            interval = interval_ms / 1000.0
            if interval < 0.001:
                raise ValueError("Minimum interval is 1 ms")

            limit = int(self.limit_input.get().strip())
            if limit < 0:
                raise ValueError("Limit cannot be negative")

            delay = float(self.delay_input.get().strip().replace(",", "."))
            if delay < 0:
                raise ValueError("Delay cannot be negative")

            action = self.action_menu.get()

            buttons = {
                "Left": mouse.Button.left,
                "Right": mouse.Button.right,
                "Middle": mouse.Button.middle
            }

            selected_button = buttons[self.target_menu.get()]
            selected_key = None

            if action == "Keyboard":
                selected_key = self.get_keyboard_key(self.key_input.get())

        except (ValueError, KeyError) as error:
            self.status.configure(
                text=f"● ERROR: {error}",
                text_color="red"
            )
            return

        self.click_count = 0
        self.counter.configure(text="0")
        self.stop_event.clear()
        self.running = True
        self.set_controls_enabled(False)

        self.status.configure(
            text="● STARTING..." if delay > 0 else "● RUNNING",
            text_color="#22c55e"
        )

        self.start_button.configure(
            text=f"STOP  ({self.current_hotkey_name})",
            state="normal",
            fg_color=STOP_COLORS["button"],
            hover_color=STOP_COLORS["hover"]
        )

        self.worker = threading.Thread(
            target=self.action_loop,
            args=(
                action,
                selected_button,
                selected_key,
                interval,
                limit,
                delay
            ),
            daemon=True
        )
        self.worker.start()

    def action_loop(
        self,
        action,
        selected_button,
        selected_key,
        interval,
        limit,
        delay
    ):
        count = 0
        error = None

        try:
            if delay > 0 and self.stop_event.wait(delay):
                self.root.after(0, self.worker_finished, error, count, limit)
                return

            self.root.after(
                0,
                lambda: self.status.configure(text="● RUNNING", text_color="#22c55e")
            )

            while not self.stop_event.is_set():
                if action == "Mouse":
                    self.mouse_controller.click(selected_button)
                elif action == "Keyboard":
                    self.keyboard_controller.press(selected_key)
                    self.keyboard_controller.release(selected_key)

                count += 1
                self.root.after(0, self.update_counter, count)

                if limit > 0 and count >= limit:
                    break

                if self.stop_event.wait(interval):
                    break

        except Exception as exception:
            error = str(exception)

        self.root.after(0, self.worker_finished, error, count, limit)

    def update_counter(self, count):
        self.click_count = count
        self.counter.configure(text=str(count))

    def worker_finished(self, error, count, limit):
        self.running = False
        self.click_count = count
        self.set_controls_enabled(True)

        self.start_button.configure(
            text=f"START  ({self.current_hotkey_name})",
            state="normal",
            fg_color=self.accent["button"],
            hover_color=self.accent["hover"]
        )

        if error:
            self.status.configure(
                text=f"● ERROR: {error[:45]}",
                text_color="red"
            )
        elif limit > 0 and count >= limit:
            self.status.configure(
                text="● COMPLETED",
                text_color="#22c55e"
            )
        else:
            self.status.configure(
                text="● STOPPED",
                text_color="gray"
            )

    def reset_counter(self):
        if self.running:
            return

        self.click_count = 0
        self.counter.configure(text="0")

    def on_close(self):
        save_settings(self.collect_settings())
        self.stop_event.set()

        if self.listener:
            self.listener.stop()

        self.root.quit()
        self.root.destroy()


if __name__ == "__main__":
    root = ctk.CTk()
    app = ClickFlow(root)
    root.mainloop()