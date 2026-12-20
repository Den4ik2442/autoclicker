# -*- coding: utf-8 -*-
"""AutoClicker 2.0 — интерфейс в стиле Windows 11 Fluent (Slate & Electric Blue) на CustomTkinter + pynput.

Зависимости:
    pip install customtkinter pynput

По умолчанию: F6 — старт/стоп, F7 — запомнить точку под курсором.
Настройки пишутся в %APPDATA%\\AutoClicker\\settings.json
(тот же файл, что у классической версии).
"""
import json
import math
import os
import random
import sys
import threading
import time
import tkinter as tk

try:
    import customtkinter as ctk
except ImportError:
    import tkinter as _tk
    from tkinter import messagebox
    _r = _tk.Tk()
    _r.withdraw()
    messagebox.showerror(
        "AutoClicker",
        "Не найден customtkinter.\n\nУстановите:\npip install customtkinter pynput",
    )
    raise SystemExit(1)

try:
    from pynput import keyboard, mouse
except ImportError:
    import tkinter as _tk
    from tkinter import messagebox
    _r = _tk.Tk()
    _r.withdraw()
    messagebox.showerror(
        "AutoClicker",
        "Не найден pynput.\n\nУстановите:\npip install customtkinter pynput",
    )
    raise SystemExit(1)


APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AutoClicker")
CFG = os.path.join(APPDIR, "settings.json")

DEFAULTS = {
    "interval": 100,
    "unit": "мс",
    "jitter": False,
    "jitter_ms": 20,
    "button": "Левая",
    "click_type": "Одинарный",
    "mode": "Бесконечно",
    "count": 100,
    "pos_mode": "Текущая позиция",
    "x": 0,
    "y": 0,
    "action": "Мышь",
    "key": "space",
    "hk_toggle": "f6",
    "hk_pick": "f7",
    "topmost": True,
}

BTN = {
    "Левая": mouse.Button.left,
    "Правая": mouse.Button.right,
    "Средняя": mouse.Button.middle,
}
UNITS = {"мс": 1, "сек": 1000, "мин": 60000}
PRESETS = (50, 100, 200, 500)

C = {
    "bg": "#0B0F17",
    "card": "#11161F",
    "card2": "#181F2C",
    "inset": "#0E131C",
    "line": "#263144",
    "line2": "#33415A",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "faint": "#64748B",
    "gold": "#3B82F6",
    "gold2": "#60A5FA",
    "ink": "#FFFFFF",
    "run": "#22C55E",
    "stop": "#F43F5E",
    "danger": "#E11D48",
    "white": "#ffffff",
}

KEY_PRETTY = {
    "space": "SPACE",
    "enter": "ENTER",
    "tab": "TAB",
    "esc": "ESC",
    "shift": "SHIFT",
    "shift_l": "SHIFT",
    "shift_r": "SHIFT",
    "ctrl": "CTRL",
    "ctrl_l": "CTRL",
    "ctrl_r": "CTRL",
    "alt": "ALT",
    "alt_l": "ALT",
    "alt_r": "ALT",
    "alt_gr": "ALT",
    "cmd": "WIN",
    "cmd_l": "WIN",
    "cmd_r": "WIN",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
    "backspace": "BACKSPACE",
    "delete": "DELETE",
    "caps_lock": "CAPS",
    "page_up": "PGUP",
    "page_down": "PGDN",
    "home": "HOME",
    "end": "END",
    "insert": "INS",
    "print_screen": "PRTSC",
    "pause": "PAUSE",
    "menu": "MENU",
    "num_lock": "NUM",
}


def lerp_color(a, b, t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    ar, ag, ab = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    br, bg, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    return "#%02x%02x%02x" % (
        int(ar + (br - ar) * t),
        int(ag + (bg - ag) * t),
        int(ab + (bb - ab) * t),
    )


def mix(bg, fg, t):
    return lerp_color(bg, fg, t)


def key_name(k):
    if isinstance(k, keyboard.Key):
        return k.name
    if isinstance(k, keyboard.KeyCode):
        if k.char:
            return k.char.lower()
        if k.vk:
            return "vk%d" % k.vk
    return None


def name_to_key(n):
    if n in keyboard.Key.__members__:
        return keyboard.Key[n]
    if isinstance(n, str) and n.startswith("vk") and n[2:].isdigit():
        return keyboard.KeyCode.from_vk(int(n[2:]))
    return keyboard.KeyCode.from_char(n)


def pretty_key(n):
    if not n:
        return "—"
    if n in KEY_PRETTY:
        return KEY_PRETTY[n]
    if n.startswith("vk"):
        return n.upper()
    return n.upper()


def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        with open(CFG, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, default in DEFAULTS.items():
                if k not in data:
                    continue
                val = data[k]
                try:
                    if isinstance(default, bool):
                        cfg[k] = bool(val)
                    elif isinstance(default, int) and not isinstance(val, bool):
                        cfg[k] = int(val)
                    elif isinstance(default, str):
                        cfg[k] = str(val)
                except Exception:
                    pass
    except Exception:
        pass
    if cfg["unit"] not in UNITS:
        cfg["unit"] = DEFAULTS["unit"]
    if cfg["button"] not in BTN:
        cfg["button"] = DEFAULTS["button"]
    if cfg["click_type"] not in ("Одинарный", "Двойной"):
        cfg["click_type"] = DEFAULTS["click_type"]
    if cfg["mode"] not in ("Бесконечно", "N"):
        cfg["mode"] = DEFAULTS["mode"]
    if cfg["pos_mode"] not in ("Текущая позиция", "Точка"):
        cfg["pos_mode"] = DEFAULTS["pos_mode"]
    if cfg["action"] not in ("Мышь", "Клавиша"):
        cfg["action"] = DEFAULTS["action"]
    cfg["interval"] = max(1, min(10_000_000, int(cfg["interval"])))
    cfg["jitter_ms"] = max(0, min(100_000, int(cfg["jitter_ms"])))
    cfg["count"] = max(1, min(1_000_000_000, int(cfg["count"])))
    return cfg


class PulseOrb(tk.Canvas):
    def __init__(self, master, size=86, bg=C["card"]):
        super().__init__(
            master, width=size, height=size, bg=bg, highlightthickness=0, bd=0
        )
        self.size = size
        self.bg = bg
        self.ring = self.create_oval(0, 0, 0, 0, outline="", width=0)
        self.core = self.create_oval(0, 0, 0, 0, outline="", width=0)
        self.glint = self.create_oval(0, 0, 0, 0, outline="", width=0)
        self.render(0.0, 0.0)

    def render(self, t, phase):
        s = self.size
        cx = cy = s / 2
        col = lerp_color(C["stop"], C["run"], t)
        pulse = (math.sin(phase) + 1) / 2
        amp = pulse * t
        ring_r = 20 + amp * 15
        core_r = 10.5 + amp * 1.4
        self.coords(self.ring, cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r)
        self.itemconfig(self.ring, fill=mix(self.bg, col, 0.16 + amp * 0.55))
        self.coords(self.core, cx - core_r, cy - core_r, cx + core_r, cy + core_r)
        self.itemconfig(self.core, fill=col)
        gr = 3.1
        gx, gy = cx - 3.6, cy - 4.2
        self.coords(self.glint, gx - gr, gy - gr, gx + gr, gy + gr)
        self.itemconfig(self.glint, fill=mix(col, C["white"], 0.62))


class PillGroup(ctk.CTkFrame):
    """Сегмент из кнопок. value в переменной не меняется, подписи можно короче."""

    def __init__(self, master, options, variable, command=None):
        super().__init__(master, fg_color=C["inset"], corner_radius=14)
        self.variable = variable
        self.command = command
        self.buttons = {}
        norm = []
        for item in options:
            if isinstance(item, (tuple, list)):
                norm.append((item[0], item[1]))
            else:
                norm.append((item, item))
        for i in range(len(norm)):
            self.grid_columnconfigure(i, weight=1)
        for i, (value, label) in enumerate(norm):
            btn = ctk.CTkButton(
                self,
                text=label,
                height=34,
                corner_radius=11,
                fg_color="transparent",
                hover_color=C["line"],
                text_color=C["muted"],
                command=lambda v=value: self.select(v),
            )
            btn.grid(row=0, column=i, sticky="ew", padx=3, pady=3)
            self.buttons[value] = btn
        self._font = None
        variable.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def set_font(self, font):
        self._font = font
        for btn in self.buttons.values():
            btn.configure(font=font)
        self.refresh()

    def select(self, value):
        if self.variable.get() != value:
            self.variable.set(value)
        else:
            self.refresh()
        if self.command:
            self.command(value)

    def refresh(self):
        cur = self.variable.get()
        font = self._font
        for value, btn in self.buttons.items():
            on = value == cur
            kwargs = dict(
                fg_color=C["gold"] if on else "transparent",
                text_color=C["ink"] if on else C["muted"],
                hover_color=C["gold2"] if on else C["line"],
            )
            if font is not None:
                kwargs["font"] = font
            btn.configure(**kwargs)


class Expander(ctk.CTkFrame):
    """Плавное раскрытие. Длинные настройки прокручиваются, не растягивая окно за экран."""

    def __init__(self, master, on_change=None):
        super().__init__(master, fg_color="transparent")
        self.on_change = on_change
        self.clip = tk.Frame(self, bg=C["bg"], height=0, bd=0, highlightthickness=0)
        self.clip.pack(fill="x")
        self.clip.pack_propagate(False)

        self.canvas = tk.Canvas(
            self.clip, bg=C["bg"], highlightthickness=0, bd=0, height=0
        )
        self.vsb = ctk.CTkScrollbar(
            self.clip,
            orientation="vertical",
            width=10,
            fg_color=C["bg"],
            button_color=C["line2"],
            button_hover_color=C["gold"],
            command=self.canvas.yview,
        )
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ctk.CTkFrame(self.canvas, fg_color=C["bg"], corner_radius=0)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", self._fit_width)
        tk.Frame.bind(self.inner, "<Configure>", self._fit_scroll, add="+")

        self._open = False
        self._job = None
        self._h = 0.0
        self._sb = False
        self.canvas.bind_all("<MouseWheel>", self._on_wheel, add="+")
        self.canvas.bind_all("<Button-4>", self._on_wheel, add="+")
        self.canvas.bind_all("<Button-5>", self._on_wheel, add="+")

    def _fit_width(self, event):
        self.canvas.itemconfigure(self._win, width=max(1, event.width))

    def _fit_scroll(self, _event=None):
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.configure(scrollregion=bbox)

    def _on_wheel(self, event):
        if self._h < 24:
            return
        try:
            x, y = self.clip.winfo_rootx(), self.clip.winfo_rooty()
            w, h = self.clip.winfo_width(), self.clip.winfo_height()
        except Exception:
            return
        if w < 10 or h < 10:
            return
        if not (x <= event.x_root <= x + w and y <= event.y_root <= y + h):
            return
        num = getattr(event, "num", None)
        delta = getattr(event, "delta", 0)
        if num == 4 or delta > 0:
            self.canvas.yview_scroll(-3, "units")
        elif num == 5 or delta < 0:
            self.canvas.yview_scroll(3, "units")

    def _max_px(self):
        try:
            sh = self.winfo_screenheight()
        except Exception:
            sh = 900
        return max(180, min(480, int(sh * 0.40)))

    def _content_px(self):
        self.inner.update_idletasks()
        return max(0, self.inner.winfo_reqheight())

    def toggle(self):
        self._open = not self._open
        if self._open:
            try:
                self.update_idletasks()
                width = self.winfo_width() or self.clip.winfo_width() or 420
                self.canvas.itemconfigure(self._win, width=max(1, width - 8))
                self.inner.update_idletasks()
                self.canvas.yview_moveto(0)
            except Exception:
                pass
        self._animate()
        return self._open

    def _target(self):
        if not self._open:
            return 0
        return min(self._content_px(), self._max_px())

    def _apply_h(self, px):
        px = max(0, int(px))
        self.clip.configure(height=px)
        self.canvas.configure(height=px)

    def _update_scrollbar(self):
        bbox = self.canvas.bbox("all")
        content_h = (bbox[3] - bbox[1]) if bbox else 0
        view_h = max(1, self.canvas.winfo_height())
        need = content_h > view_h + 8 and self._h > 24
        if need and not self._sb:
            self.vsb.pack(side="right", fill="y", padx=(2, 0), pady=4)
            self.canvas.configure(yscrollcommand=self.vsb.set)
            self._sb = True
        elif not need and self._sb:
            self.canvas.configure(yscrollcommand=None)
            self.vsb.pack_forget()
            self._sb = False

    def _animate(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        target = self._target()
        diff = target - self._h
        if abs(diff) < 1.5:
            self._h = float(target)
            self._apply_h(self._h)
            self._update_scrollbar()
            if self.on_change:
                self.on_change()
            return
        self._h += diff * 0.34
        self._apply_h(self._h)
        if self.on_change:
            self.on_change()
        self._job = self.after(16, self._animate)


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_cfg()
        self.running = False
        self.count = 0
        self.session = 0
        self.binding = None
        self._picking = False
        self._alive = True
        self._hint = None
        self._vis = 0.0
        self._phase = 0.0
        self._flash = 0.0
        self._num_flash = 0.0
        self._btn_sig = None
        self._num_col = None
        self._accent_col = None
        self._border_col = None
        self._title_col = None
        self._count_ui_at = 0.0
        self._count_dirty = False
        self._prog_vis = None
        self._geom_h = None
        self._geom = None
        self.params = dict(self.cfg)
        self.hot = {
            "toggle": self.cfg["hk_toggle"],
            "pick": self.cfg["hk_pick"],
            "action": self.cfg["action"],
            "key": self.cfg["key"],
        }
        self.mc = mouse.Controller()
        self.kc = keyboard.Controller()

        ctk.set_appearance_mode("dark")
        root.title("AutoClicker")
        root.configure(fg_color=C["bg"])
        root.resizable(False, False)
        try:
            root.attributes("-alpha", 0.0)
        except Exception:
            pass

        self.f_brand = ctk.CTkFont(family="Segoe UI", size=18, weight="bold")
        self.f_status = ctk.CTkFont(family="Segoe UI Variable Display", size=24, weight="bold")
        self.f_sub = ctk.CTkFont(family="Segoe UI", size=13)
        self.f_count = ctk.CTkFont(family="Segoe UI Variable Display", size=46, weight="bold")
        self.f_body = ctk.CTkFont(family="Segoe UI", size=13)
        self.f_body_b = ctk.CTkFont(family="Segoe UI", size=14, weight="bold")
        self.f_small = ctk.CTkFont(family="Segoe UI", size=12)
        self.f_section = ctk.CTkFont(family="Segoe UI", size=11, weight="bold")
        self.f_btn = ctk.CTkFont(family="Segoe UI", size=20, weight="bold")
        self.f_num = ctk.CTkFont(family="Segoe UI", size=28, weight="bold")
        self.f_step = ctk.CTkFont(family="Segoe UI", size=22, weight="bold")

        c = self.cfg
        self.v = {}
        for k, default in DEFAULTS.items():
            if isinstance(default, bool):
                self.v[k] = tk.BooleanVar(value=c[k])
            elif isinstance(default, int):
                self.v[k] = tk.IntVar(value=c[k])
            else:
                self.v[k] = tk.StringVar(value=c[k])

        self._build()
        for var in self.v.values():
            var.trace_add("write", self._on_var)
        self.v["topmost"].trace_add("write", lambda *_: self.apply_top())
        self.apply_top()
        self._dark_titlebar()
        self.refresh_quiet()
        self._paint_pin()
        self.center()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.kl = keyboard.Listener(on_press=self.on_key)
        self.kl.daemon = True
        self.kl.start()
        root.after(30, self._fade_in)
        root.after(40, self._anim)

    # ---------- layout ----------

    def _build(self):
        self.shell = ctk.CTkFrame(self.root, fg_color="transparent")
        self.shell.pack(fill="both", expand=True, padx=22, pady=18)
        self.shell.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self.shell, fg_color="transparent")
        header.pack(fill="x")
        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.pack(side="left")
        ctk.CTkLabel(
            brand, text="AUTOCLICKER", font=self.f_brand, text_color=C["text"], anchor="w"
        ).pack(anchor="w")
        mark = ctk.CTkFrame(brand, width=36, height=3, fg_color=C["gold"], corner_radius=2)
        mark.pack(anchor="w", pady=(5, 0))
        mark.pack_propagate(False)

        self.pin_btn = ctk.CTkButton(
            header,
            text="Поверх",
            width=118,
            height=32,
            corner_radius=12,
            font=self.f_small,
            fg_color="transparent",
            hover_color=C["card2"],
            text_color=C["muted"],
            border_width=1,
            border_color=C["line"],
            command=self._toggle_pin,
        )
        self.pin_btn.pack(side="right", pady=(2, 0))

        self.status_card = ctk.CTkFrame(
            self.shell,
            fg_color=C["card"],
            corner_radius=14,
            border_width=1,
            border_color=C["line"],
        )
        self.status_card.pack(fill="x", pady=(18, 0))
        self.status_card.grid_columnconfigure(2, weight=1)

        self.status_accent = ctk.CTkFrame(
            self.status_card, width=5, height=52, corner_radius=3, fg_color=C["stop"]
        )
        self.status_accent.grid(row=0, column=0, padx=(16, 0), pady=18)
        self.status_accent.grid_propagate(False)

        try:
            sc = float(ctk.ScalingTracker.get_widget_scaling(self.root) or 1)
        except Exception:
            sc = 1.0
        self.orb = PulseOrb(self.status_card, size=max(72, int(86 * sc)), bg=C["card"])
        self.orb.grid(row=0, column=1, padx=(10, 8), pady=10)

        text_col = ctk.CTkFrame(self.status_card, fg_color="transparent")
        text_col.grid(row=0, column=2, sticky="w", padx=(4, 18))
        self.status_title = ctk.CTkLabel(
            text_col, text="Остановлен", font=self.f_status, text_color=C["stop"], anchor="w"
        )
        self.status_title.pack(anchor="w")
        self.status_sub = ctk.CTkLabel(
            text_col,
            text="",
            font=self.f_sub,
            text_color=C["muted"],
            anchor="w",
            wraplength=320,
        )
        self.status_sub.pack(anchor="w", pady=(2, 0))

        self.count_wrap = ctk.CTkFrame(self.shell, fg_color="transparent")
        self.count_wrap.pack(fill="x", pady=(16, 0))
        self.count_lbl = ctk.CTkLabel(
            self.count_wrap, text="0", font=self.f_count, text_color=C["text"]
        )
        self.count_lbl.pack()
        self.count_cap = ctk.CTkLabel(
            self.count_wrap, text="готово к запуску", font=self.f_sub, text_color=C["faint"]
        )
        self.count_cap.pack(pady=(0, 2))
        self.progress = ctk.CTkProgressBar(
            self.count_wrap,
            height=5,
            corner_radius=3,
            fg_color=C["card2"],
            progress_color=C["gold"],
        )
        self.progress.set(0)

        self.interval_card = ctk.CTkFrame(
            self.shell,
            fg_color=C["card"],
            corner_radius=14,
            border_width=1,
            border_color=C["line"],
        )
        self.interval_card.pack(fill="x", pady=(8, 0))
        inner = ctk.CTkFrame(self.interval_card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)

        top = ctk.CTkFrame(inner, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(
            top, text="ИНТЕРВАЛ", font=self.f_section, text_color=C["faint"]
        ).pack(side="left")
        self.cps_lbl = ctk.CTkLabel(
            top, text="", font=self.f_small, text_color=C["gold"]
        )
        self.cps_lbl.pack(side="right")

        stepper = ctk.CTkFrame(inner, fg_color="transparent")
        stepper.pack(fill="x", pady=(12, 8))
        stepper.grid_columnconfigure(1, weight=1)
        self.minus_btn = self._round_btn(stepper, "−", lambda: self.step_interval(-1))
        self.minus_btn.grid(row=0, column=0, padx=(0, 10))
        self.interval_entry = ctk.CTkEntry(
            stepper,
            height=52,
            font=self.f_num,
            justify="center",
            corner_radius=12,
            fg_color=C["inset"],
            border_width=1,
            border_color=C["line"],
            text_color=C["text"],
        )
        self.interval_entry.grid(row=0, column=1, sticky="ew")
        self.interval_entry.insert(0, str(self.cfg["interval"]))
        self.interval_entry.bind("<KeyRelease>", self._on_interval_key)
        self.interval_entry.bind("<FocusOut>", self._on_interval_focus_out)
        self.interval_entry.bind("<Up>", self._interval_up)
        self.interval_entry.bind("<Down>", self._interval_down)
        self.interval_entry.bind("<MouseWheel>", self._interval_wheel)
        self.interval_entry.bind("<Button-4>", lambda e: self._wheel_dir(1))
        self.interval_entry.bind("<Button-5>", lambda e: self._wheel_dir(-1))
        self.plus_btn = self._round_btn(stepper, "+", lambda: self.step_interval(1))
        self.plus_btn.grid(row=0, column=2, padx=(10, 0))

        self.unit_pills = PillGroup(inner, ["мс", "сек", "мин"], self.v["unit"])
        self.unit_pills.set_font(self.f_body_b)
        self.unit_pills.pack(fill="x", pady=(4, 10))

        presets = ctk.CTkFrame(inner, fg_color="transparent")
        presets.pack(fill="x")
        for i in range(len(PRESETS)):
            presets.grid_columnconfigure(i, weight=1)
        self.preset_btns = {}
        for i, ms in enumerate(PRESETS):
            btn = ctk.CTkButton(
                presets,
                text=str(ms),
                height=34,
                corner_radius=12,
                font=self.f_body_b,
                fg_color=C["inset"],
                hover_color=C["card2"],
                text_color=C["muted"],
                border_width=1,
                border_color=C["line"],
                command=lambda v=ms: self.apply_preset(v),
            )
            btn.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))
            self.preset_btns[ms] = btn

        self.start_btn = ctk.CTkButton(
            self.shell,
            text="СТАРТ",
            width=430,
            height=68,
            corner_radius=12,
            font=self.f_btn,
            fg_color=C["gold"],
            hover_color=C["gold2"],
            text_color=C["ink"],
            command=self.toggle,
        )
        self.start_btn.pack(fill="x", pady=(14, 0))

        self.set_btn = ctk.CTkButton(
            self.shell,
            text="Параметры     ▾",
            width=430,
            anchor="w",
            height=48,
            corner_radius=12,
            font=self.f_body_b,
            fg_color=C["card"],
            hover_color=C["card2"],
            text_color=C["text"],
            border_width=1,
            border_color=C["line"],
            command=self.toggle_settings,
        )
        self.set_btn.pack(fill="x", pady=(10, 0))

        self.expander = Expander(self.shell, on_change=self.sync_size)
        self.expander.pack(fill="x", pady=(10, 0))
        self._build_settings(self.expander.inner)

    def _round_btn(self, parent, text, command):
        return ctk.CTkButton(
            parent,
            text=text,
            width=52,
            height=52,
            corner_radius=18,
            font=self.f_step,
            fg_color=C["card2"],
            hover_color=C["line2"],
            text_color=C["gold"],
            border_width=1,
            border_color=C["line"],
            command=command,
        )

    def _section(self, parent, title):
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(
            wrap, text=title.upper(), font=self.f_section, text_color=C["faint"], anchor="w"
        ).pack(fill="x", padx=4, pady=(2, 6))
        card = ctk.CTkFrame(
            wrap, fg_color=C["card"], corner_radius=12, border_width=1, border_color=C["line"]
        )
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)
        return inner

    def _field_label(self, parent, text):
        return ctk.CTkLabel(
            parent, text=text, font=self.f_small, text_color=C["muted"], anchor="w"
        )

    def _menu(self, parent, values, var):
        return ctk.CTkOptionMenu(
            parent,
            values=values,
            variable=var,
            height=36,
            font=self.f_body,
            fg_color=C["inset"],
            button_color=C["card2"],
            button_hover_color=C["line2"],
            dropdown_fg_color=C["card"],
            dropdown_hover_color=C["line"],
            dropdown_text_color=C["text"],
            text_color=C["text"],
            corner_radius=10,
        )

    def _ghost_btn(self, parent, text, command):
        return ctk.CTkButton(
            parent,
            text=text,
            height=36,
            corner_radius=10,
            font=self.f_body_b,
            fg_color=C["inset"],
            hover_color=C["line"],
            text_color=C["text"],
            border_width=1,
            border_color=C["line"],
            command=command,
        )

    def _check(self, parent, text, var, command=None):
        return ctk.CTkCheckBox(
            parent,
            text=text,
            variable=var,
            command=command,
            font=self.f_body,
            text_color=C["text"],
            fg_color=C["gold"],
            hover_color=C["gold2"],
            border_color=C["line2"],
            checkmark_color=C["ink"],
            checkbox_width=22,
            checkbox_height=22,
            corner_radius=6,
            onvalue=True,
            offvalue=False,
        )

    def _build_settings(self, parent):
        pad = ctk.CTkFrame(parent, fg_color="transparent")
        pad.pack(fill="x", pady=(2, 0))

        box = self._section(pad, "Действие")
        self.action_pills = PillGroup(
            box,
            [("Мышь", "Клик мышью"), ("Клавиша", "Клавиша")],
            self.v["action"],
        )
        self.action_pills.set_font(self.f_body)
        self.action_pills.pack(fill="x")

        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", pady=(12, 0))
        row.grid_columnconfigure((0, 1), weight=1)
        self._field_label(row, "Кнопка").grid(row=0, column=0, sticky="w")
        self._field_label(row, "Тип клика").grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.btn_menu = self._menu(row, list(BTN), self.v["button"])
        self.btn_menu.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.type_menu = self._menu(row, ["Одинарный", "Двойной"], self.v["click_type"])
        self.type_menu.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(4, 0))

        rowk = ctk.CTkFrame(box, fg_color="transparent")
        rowk.pack(fill="x", pady=(12, 0))
        rowk.grid_columnconfigure(1, weight=1)
        self._field_label(rowk, "Клавиша").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.key_btn = self._ghost_btn(rowk, "", lambda: self.bind("key"))
        self.key_btn.grid(row=0, column=1, sticky="ew")

        box = self._section(pad, "Повтор")
        self.mode_pills = PillGroup(
            box,
            [("Бесконечно", "Бесконечно"), ("N", "N раз")],
            self.v["mode"],
        )
        self.mode_pills.set_font(self.f_body)
        self.mode_pills.pack(fill="x")
        rowc = ctk.CTkFrame(box, fg_color="transparent")
        rowc.pack(fill="x", pady=(12, 0))
        rowc.grid_columnconfigure(1, weight=1)
        self._field_label(rowc, "Сколько раз").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.count_entry = self._int_entry(rowc, self.v["count"], 120)
        self.count_entry.grid(row=0, column=1, sticky="ew")

        box = self._section(pad, "Позиция")
        self.pos_pills = PillGroup(
            box,
            [("Текущая позиция", "Под курсором"), ("Точка", "Фиксированная")],
            self.v["pos_mode"],
        )
        self.pos_pills.set_font(self.f_body)
        self.pos_pills.pack(fill="x")
        rowp = ctk.CTkFrame(box, fg_color="transparent")
        rowp.pack(fill="x", pady=(12, 0))
        rowp.grid_columnconfigure(0, weight=1)
        self.pt_lbl = ctk.CTkLabel(
            rowp, text="", font=self.f_body, text_color=C["text"], anchor="w"
        )
        self.pt_lbl.grid(row=0, column=0, sticky="w")
        self.pick_btn = self._ghost_btn(rowp, "Выбрать точку", self.pick_click)
        self.pick_btn.grid(row=0, column=1, sticky="e", padx=(10, 0))

        box = self._section(pad, "Разброс")
        self.jitter_check = self._check(box, "Случайный разброс", self.v["jitter"])
        self.jitter_check.pack(anchor="w")
        rowj = ctk.CTkFrame(box, fg_color="transparent")
        rowj.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(rowj, text="±", font=self.f_body, text_color=C["muted"]).pack(side="left")
        self.jitter_entry = self._int_entry(rowj, self.v["jitter_ms"], 90)
        self.jitter_entry.pack(side="left", padx=8)
        ctk.CTkLabel(rowj, text="мс", font=self.f_body, text_color=C["muted"]).pack(side="left")

        box = self._section(pad, "Горячие клавиши")
        ctk.CTkLabel(
            box,
            text="Работают в любом окне",
            font=self.f_small,
            text_color=C["faint"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        def hk_row(title, attr, what):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", pady=(0, 8))
            row.grid_columnconfigure(1, weight=1)
            self._field_label(row, title).grid(row=0, column=0, sticky="w", padx=(0, 10))
            btn = self._ghost_btn(row, "", lambda w=what: self.bind(w))
            btn.grid(row=0, column=1, sticky="ew")
            setattr(self, attr, btn)

        hk_row("Старт / стоп", "hk_toggle_btn", "hk_toggle")
        hk_row("Выбор точки", "hk_pick_btn", "hk_pick")
        self.top_check = self._check(box, "Поверх всех окон", self.v["topmost"])
        self.top_check.pack(anchor="w", pady=(4, 0))
        ctk.CTkFrame(pad, fg_color="transparent", height=8).pack(fill="x")

    def _int_entry(self, parent, var, width):
        entry = ctk.CTkEntry(
            parent,
            width=width,
            height=36,
            font=self.f_body,
            justify="center",
            corner_radius=10,
            fg_color=C["inset"],
            border_color=C["line"],
            border_width=1,
            text_color=C["text"],
        )
        entry.insert(0, str(var.get()))

        def commit(restore):
            raw = "".join(ch for ch in entry.get() if ch.isdigit())[:9]
            if entry.get() != raw:
                entry.delete(0, "end")
                entry.insert(0, raw)
            if raw:
                num = int(raw)
                if var.get() != num:
                    var.set(num)
            elif restore:
                entry.delete(0, "end")
                entry.insert(0, str(max(0, var.get())))

        entry.bind("<KeyRelease>", lambda _e: commit(False))
        entry.bind("<FocusOut>", lambda _e: commit(True))
        return entry

    # ---------- window chrome ----------

    def center(self):
        self.root.update_idletasks()
        w = max(self.root.winfo_reqwidth(), 360)
        h = max(self.root.winfo_reqheight(), 480)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 6)
        self._geom = (w, h)
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))

    def sync_size(self):
        if not self._alive:
            return
        try:
            self.root.update_idletasks()
            w = self.root.winfo_reqwidth()
            h = self.root.winfo_reqheight()
        except Exception:
            return
        if w < 200 or h < 200:
            return
        prev = self._geom
        if prev and abs(prev[0] - w) <= 2 and abs(prev[1] - h) <= 2:
            return
        self._geom = (w, h)
        x, y = self.root.winfo_x(), self.root.winfo_y()
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))

    def _dark_titlebar(self):
        if sys.platform != "win32":
            return
        try:
            import ctypes

            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
            )
        except Exception:
            pass

    def _fade_in(self, alpha=0.0):
        if not self._alive:
            return
        alpha = min(1.0, alpha + 0.12)
        try:
            self.root.attributes("-alpha", alpha)
        except Exception:
            return
        if alpha < 1:
            self.root.after(16, lambda: self._fade_in(alpha))

    def toggle_settings(self):
        opened = self.expander.toggle()
        self.set_btn.configure(text="Параметры     ▴" if opened else "Параметры     ▾")

    def apply_top(self, *_):
        try:
            self.root.attributes("-topmost", bool(self.get("topmost")))
        except Exception:
            pass
        if getattr(self, "pin_btn", None) is not None:
            self._paint_pin()

    def _toggle_pin(self):
        self.v["topmost"].set(not bool(self.get("topmost")))

    def _paint_pin(self):
        on = bool(self.get("topmost"))
        self.pin_btn.configure(
            text="Не поверх" if not on else "Поверх",
            fg_color=C["gold"] if on else "transparent",
            text_color=C["ink"] if on else C["muted"],
            border_color=C["gold"] if on else C["line"],
            hover_color=C["gold2"] if on else C["card2"],
        )

    # ---------- state ----------

    def get(self, k):
        try:
            val = self.v[k].get()
        except Exception:
            return DEFAULTS[k]
        default = DEFAULTS[k]
        if isinstance(default, bool):
            return bool(val)
        if isinstance(default, int) and not isinstance(default, bool):
            try:
                return int(val)
            except Exception:
                return default
        return val

    def _on_var(self, *_):
        self.params = {k: self.get(k) for k in DEFAULTS}
        self.hot["toggle"] = self.params["hk_toggle"]
        self.hot["pick"] = self.params["hk_pick"]
        self.hot["action"] = self.params["action"]
        self.hot["key"] = self.params["key"]
        self.save()
        if getattr(self, "status_sub", None) is not None:
            self.refresh_quiet()

    def save(self):
        try:
            os.makedirs(APPDIR, exist_ok=True)
            with open(CFG, "w", encoding="utf-8") as f:
                json.dump({k: self.get(k) for k in DEFAULTS}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _cps_text(self):
        ms = max(1, self.get("interval")) * UNITS.get(self.get("unit"), 1)
        hz = 1000.0 / ms
        if self.get("jitter"):
            tail = "  ±%d" % self.get("jitter_ms")
        else:
            tail = ""
        if hz >= 10:
            rate = "%.0f кл/с" % hz
        elif hz >= 1:
            rate = "%.1f кл/с" % hz
        elif ms < 60000:
            rate = "раз в %.1f с" % (ms / 1000.0)
        else:
            rate = "раз в %.1f мин" % (ms / 60000.0)
        return rate + tail

    def _position_short(self):
        if self.get("pos_mode") == "Точка":
            return "X %d   Y %d" % (self.get("x"), self.get("y"))
        return "под курсором"

    def _sync_point_label(self):
        self.pt_lbl.configure(text="X  %d      Y  %d" % (self.get("x"), self.get("y")))

    def refresh_bind_buttons(self):
        mapping = (
            ("key", self.key_btn, pretty_key(self.get("key"))),
            ("hk_toggle", self.hk_toggle_btn, pretty_key(self.get("hk_toggle"))),
            ("hk_pick", self.hk_pick_btn, pretty_key(self.get("hk_pick"))),
        )
        for name, btn, label in mapping:
            if self.binding == name:
                btn.configure(text="Нажмите клавишу…", fg_color=C["gold"], text_color=C["ink"])
            else:
                btn.configure(text=label, fg_color=C["inset"], text_color=C["text"])

    def _refresh_presets(self):
        cur = self.get("interval")
        unit = self.get("unit")
        for ms, btn in self.preset_btns.items():
            on = unit == "мс" and cur == ms
            btn.configure(
                fg_color=C["gold"] if on else C["inset"],
                text_color=C["ink"] if on else C["muted"],
                border_color=C["gold"] if on else C["line"],
                hover_color=C["gold2"] if on else C["card2"],
            )

    def _render_subtitle(self):
        if self._hint:
            text = self._hint
        elif self.running:
            if self.get("action") == "Клавиша":
                where = "клавиша " + pretty_key(self.get("key"))
            else:
                where = self._position_short()
            text = "%s    ·    %s" % (self._cps_text(), where)
        else:
            text = "%s  —  старт      %s  —  точка" % (
                pretty_key(self.get("hk_toggle")),
                pretty_key(self.get("hk_pick")),
            )
        self.status_sub.configure(text=text)

    def render_count(self):
        self.count_lbl.configure(text=f"{self.count:,}".replace(",", " "))
        limited = self.get("mode") == "N"
        total = max(1, self.get("count"))
        if limited:
            self.count_cap.configure(text="из %d" % total)
            self.progress.set(min(1.0, self.count / float(total)))
        elif self.running or self.count:
            self.count_cap.configure(text="кликов")
        else:
            self.count_cap.configure(text="готово к запуску")
        if limited != self._prog_vis:
            self._prog_vis = limited
            if limited:
                self.progress.pack(fill="x", padx=70, pady=(10, 0))
            else:
                self.progress.pack_forget()
            self.root.after(30, self.sync_size)

    def refresh_quiet(self):
        self.cps_lbl.configure(text=self._cps_text())
        self._refresh_presets()
        self._sync_point_label()
        self.refresh_bind_buttons()
        self._render_subtitle()
        self.render_count()
        self.status_title.configure(text="Работает" if self.running else "Остановлен")

    def update_ui(self):
        self._flash = 1.0
        self._hint = None
        self.refresh_quiet()

    # ---------- interval ----------

    def _write_interval_entry(self, value):
        self.interval_entry.delete(0, "end")
        self.interval_entry.insert(0, str(int(value)))

    def _commit_interval_entry(self, restore):
        raw = "".join(ch for ch in self.interval_entry.get() if ch.isdigit())[:9]
        if self.interval_entry.get() != raw:
            self.interval_entry.delete(0, "end")
            self.interval_entry.insert(0, raw)
        if raw:
            num = max(1, int(raw))
            if self.get("interval") != num:
                self.v["interval"].set(num)
            return num
        if restore:
            self._write_interval_entry(self.get("interval"))
        return self.get("interval")

    def _on_interval_key(self, _e=None):
        self._commit_interval_entry(False)

    def _on_interval_focus_out(self, _e=None):
        self._commit_interval_entry(True)

    def set_interval(self, value):
        value = max(1, min(10_000_000, int(value)))
        self._num_flash = 1.0
        self._write_interval_entry(value)
        if self.get("interval") != value:
            self.v["interval"].set(value)
        else:
            self.refresh_quiet()

    def step_interval(self, direction):
        self._commit_interval_entry(True)
        unit = self.get("unit")
        cur = self.get("interval")
        if unit == "мс":
            if cur >= 1000:
                step = 100
            elif cur >= 300:
                step = 50
            elif cur >= 100:
                step = 10
            else:
                step = 5
        else:
            step = 1
        self.set_interval(max(1, cur + direction * step))

    def apply_preset(self, ms):
        if self.get("unit") != "мс":
            self.v["unit"].set("мс")
        self.set_interval(ms)

    def _interval_up(self, _e=None):
        self.step_interval(1)
        return "break"

    def _interval_down(self, _e=None):
        self.step_interval(-1)
        return "break"

    def _wheel_dir(self, direction):
        self.step_interval(direction)
        return "break"

    def _interval_wheel(self, e):
        delta = getattr(e, "delta", 0)
        self.step_interval(1 if delta > 0 else -1)
        return "break"

    # ---------- hotkeys / point ----------

    def bind(self, what):
        try:
            self.root.focus_set()
        except Exception:
            pass
        self.binding = what
        self._picking = False
        if what == "key":
            self._hint = "Нажмите клавишу, которую нужно повторять"
        else:
            self._hint = "Нажмите клавишу    ·    Esc — отмена"
        self.refresh_bind_buttons()
        self._render_subtitle()

    def on_key(self, k):
        n = key_name(k)
        if not n:
            return
        if self.binding:
            what = self.binding
            if what != "key" and n == "esc":
                self.binding = None
                self.ui(self._end_bind_ui)
                return
            self.binding = None

            def apply():
                self.v[what].set(n)
                self._end_bind_ui()

            self.ui(apply)
            return
        if self.running and self.hot.get("action") == "Клавиша" and n == self.hot.get("key"):
            return
        if n == self.hot.get("toggle"):
            self.ui(self.toggle)
        elif n == self.hot.get("pick"):
            self.ui(self.set_point)

    def _end_bind_ui(self):
        self._hint = None
        self.refresh_quiet()

    def set_point(self):
        x, y = self.mc.position
        self.v["x"].set(int(x))
        self.v["y"].set(int(y))
        self.v["pos_mode"].set("Точка")
        self._picking = False
        self._hint = None
        self._sync_point_label()

    def pick_click(self):
        self._picking = True
        self.binding = None
        self._hint = "Кликните в место, куда кликать"
        self.pt_lbl.configure(text="Кликните в нужное место…")
        self.refresh_bind_buttons()
        self._render_subtitle()

        def on_click(x, y, _b, pressed):
            if not pressed:
                return None
            def apply():
                self._picking = False
                self._hint = None
                self.v["x"].set(int(x))
                self.v["y"].set(int(y))
                self.v["pos_mode"].set("Точка")
                self._sync_point_label()
                self.refresh_quiet()
            self.ui(apply)
            return False

        def arm():
            if not self._alive or not self._picking:
                return
            listener = mouse.Listener(on_click=on_click)
            listener.daemon = True
            listener.start()

        self.root.after(200, arm)

    # ---------- run ----------

    def toggle(self):
        if self.running:
            self.running = False
            self.session += 1
            self.update_ui()
            return
        self.running = True
        self.count = 0
        self.session += 1
        sid = self.session
        self.params = {k: self.get(k) for k in DEFAULTS}
        threading.Thread(target=self.worker, args=(sid,), daemon=True).start()
        self.update_ui()

    def worker(self, sid):
        while self.running and self.session == sid:
            p = self.params or {}
            try:
                if p.get("action") == "Клавиша":
                    key = name_to_key(p.get("key") or "space")
                    self.kc.press(key)
                    self.kc.release(key)
                else:
                    if p.get("pos_mode") == "Точка":
                        self.mc.position = (int(p.get("x") or 0), int(p.get("y") or 0))
                    nclicks = 2 if p.get("click_type") == "Двойной" else 1
                    self.mc.click(BTN.get(p.get("button"), mouse.Button.left), nclicks)
            except Exception:
                pass
            self.count += 1
            self._schedule_count()
            limit = max(1, int(p.get("count") or 1)) if p.get("mode") == "N" else None
            if limit and self.count >= limit:
                break
            base = max(1, int(p.get("interval") or 1)) * UNITS.get(p.get("unit"), 1)
            if p.get("jitter"):
                j = abs(int(p.get("jitter_ms") or 0))
                if j:
                    base += random.randint(-j, j)
            end = time.perf_counter() + max(1, base) / 1000.0
            while self.running and self.session == sid and time.perf_counter() < end:
                time.sleep(min(0.01, max(0.0, end - time.perf_counter())))
        if self.session == sid:
            self.running = False
            self.ui(self.update_ui)

    def _schedule_count(self):
        def bump():
            if not self._alive:
                return
            now = time.perf_counter()
            if now - self._count_ui_at < 0.05:
                self._count_dirty = True
                return
            self._count_ui_at = now
            self._count_dirty = False
            self.render_count()

        self.ui(bump)

    def ui(self, fn):
        if not self._alive:
            return
        try:
            self.root.after(0, fn)
        except Exception:
            pass

    # ---------- animation ----------

    def _anim(self):
        if not self._alive:
            return
        try:
            target = 1.0 if self.running else 0.0
            self._vis += (target - self._vis) * 0.18
            if abs(self._vis - target) < 0.01:
                self._vis = target
            if self.running or self._vis > 0.02:
                self._phase += 0.16
            self._flash *= 0.78
            if self._flash < 0.03:
                self._flash = 0.0
            self._num_flash *= 0.84
            if self._num_flash < 0.03:
                self._num_flash = 0.0

            self.orb.render(self._vis, self._phase)

            accent = lerp_color(C["stop"], C["run"], self._vis)
            border = lerp_color(C["line"], accent, 0.45 + 0.55 * self._vis)
            if self.running:
                pulse = (math.sin(self._phase) + 1) / 2
                border = lerp_color(border, accent, 0.15 + 0.45 * pulse)
                accent = lerp_color(accent, C["white"], 0.08 * pulse)
            if accent != self._accent_col:
                self._accent_col = accent
                self.status_accent.configure(fg_color=accent)
            if border != self._border_col:
                self._border_col = border
                self.status_card.configure(border_color=border)
            title = lerp_color(C["stop"], C["run"], self._vis)
            if title != self._title_col:
                self._title_col = title
                self.status_title.configure(text_color=title)

            base = lerp_color(C["gold"], C["danger"], self._vis)
            col = lerp_color(base, C["white"], self._flash * 0.62)
            hover = lerp_color(col, "#000000", 0.14)
            text_c = C["ink"] if self._vis < 0.55 else C["white"]
            label = "СТОП" if self.running else "СТАРТ"
            sig = (col, hover, text_c, label)
            if sig != self._btn_sig:
                self._btn_sig = sig
                self.start_btn.configure(
                    fg_color=col, hover_color=hover, text_color=text_c, text=label
                )

            num = lerp_color(C["text"], C["gold"], self._num_flash)
            if num != self._num_col:
                self._num_col = num
                self.interval_entry.configure(text_color=num)

            if self._count_dirty:
                self._count_ui_at = time.perf_counter()
                self._count_dirty = False
                self.render_count()

            self.root.after(32, self._anim)
        except Exception:
            if self._alive:
                try:
                    self.root.after(80, self._anim)
                except Exception:
                    pass

    def close(self):
        self._alive = False
        self.running = False
        self.session += 1
        try:
            self.kl.stop()
        except Exception:
            pass
        self.save()
        try:
            self.root.destroy()
        except Exception:
            pass


def main():
    root = ctk.CTk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
