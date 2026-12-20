# -*- coding: utf-8 -*-
"""AutoClicker 2.1 — компактный игровой HUD (неон: бирюзовый / фиолетовый).

pip install customtkinter pynput
F6 — старт/стоп, F7 — запомнить точку под курсором (переназначаются).
Настройки: %APPDATA%\\AutoClicker\\settings.json
"""
import json, os, queue, random, sys, threading, time
import customtkinter as ctk
from pynput import keyboard, mouse

APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AutoClicker")
CFG = os.path.join(APPDIR, "settings.json")
DEFAULTS = {"interval": 100, "unit": "мс", "jitter": False, "jitter_ms": 20, "button": "Левая",
            "click_type": "Одинарный", "mode": "Бесконечно", "count": 100, "pos_mode": "Текущая позиция",
            "x": 0, "y": 0, "action": "Мышь", "key": "space", "hk_toggle": "f6", "hk_pick": "f7", "topmost": True}
BTN = {"Левая": mouse.Button.left, "Правая": mouse.Button.right, "Средняя": mouse.Button.middle}
BTN_SHORT = {"ЛКМ": "Левая", "ПКМ": "Правая", "СКМ": "Средняя"}
UNITS = {"мс": 1, "сек": 1000, "мин": 60000}
PRESETS = (10, 50, 100, 250, 500)
C = {"bg": "#090B12", "card": "#101420", "tile": "#151B2B", "line": "#232D45", "text": "#E6EAF5",
     "muted": "#8A93AD", "faint": "#5B6480", "cyan": "#06B6D4", "violet": "#8B5CF6", "run": "#10B981",
     "stop": "#F43F5E", "hover": "#1C2438"}
F = "Segoe UI"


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
    return (n or "—").replace("_l", "").replace("_r", "").upper()


def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        with open(CFG, encoding="utf-8") as f:
            data = json.load(f)
        for k, d in DEFAULTS.items():
            if k in data:
                try:
                    cfg[k] = bool(data[k]) if isinstance(d, bool) else int(data[k]) if isinstance(d, int) else str(data[k])
                except Exception:
                    pass
    except Exception:
        pass
    for k, ok in (("unit", UNITS), ("button", BTN), ("click_type", ("Одинарный", "Двойной")),
                  ("mode", ("Бесконечно", "N")), ("pos_mode", ("Текущая позиция", "Точка")), ("action", ("Мышь", "Клавиша"))):
        if cfg[k] not in ok:
            cfg[k] = DEFAULTS[k]
    cfg["interval"] = max(1, min(10_000_000, cfg["interval"]))
    cfg["jitter_ms"] = max(0, min(100_000, cfg["jitter_ms"]))
    cfg["count"] = max(1, min(1_000_000_000, cfg["count"]))
    return cfg


def resource(name):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)


class Seg(ctk.CTkFrame):
    """Сегментированные пилюли."""
    def __init__(self, master, values, get, set_, accent=C["cyan"], width=None, h=28):
        super().__init__(master, fg_color=C["tile"], corner_radius=8, border_width=1, border_color=C["line"])
        self.get, self.set_, self.accent, self.btns = get, set_, accent, {}
        for v in values:
            b = ctk.CTkButton(self, text=v, height=h - 6, width=width or 40, corner_radius=6, border_width=0,
                              font=ctk.CTkFont(family=F, size=12, weight="bold"), command=lambda v=v: self.pick(v))
            b.pack(side="left", padx=2, pady=2, fill="x", expand=True)
            self.btns[v] = b
        self.refresh()

    def pick(self, v):
        self.set_(v)
        self.refresh()

    def refresh(self):
        cur = self.get()
        for v, b in self.btns.items():
            on = v == cur
            b.configure(fg_color=self.accent if on else C["tile"], hover_color=self.accent if on else C["hover"],
                        text_color="#FFFFFF" if on else C["muted"])


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_cfg()
        self.running, self.count, self.session, self.binding = False, 0, 0, None
        self.q = queue.Queue()
        self.mc, self.kc = mouse.Controller(), keyboard.Controller()
        self.adv_open = False
        ctk.set_appearance_mode("dark")
        root.title("AutoClicker")
        root.configure(fg_color=C["bg"])
        root.resizable(False, False)
        try:
            root.iconbitmap(resource("icon.ico"))
        except Exception:
            pass
        self.f = {s: ctk.CTkFont(family=F, size=s, weight="bold") for s in (10, 11, 12, 13, 15, 26)}
        self.fn = ctk.CTkFont(family=F, size=12)
        self._build()
        self.apply_top()
        self.refresh_all()
        self.kl = keyboard.Listener(on_press=self.on_key)
        self.kl.daemon = True
        self.kl.start()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Return>", lambda e: self.commit_interval())
        self.pump()
        self.resize()

    # ---------- UI ----------
    def card(self, parent, **kw):
        return ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=12, border_width=1, border_color=C["line"], **kw)

    def lbl(self, parent, text, size=10, color=None, bold=True):
        return ctk.CTkLabel(parent, text=text, font=self.f[size] if bold else self.fn, text_color=color or C["faint"], height=20)

    def small_btn(self, parent, text, cmd, w=30, border=C["line"]):
        return ctk.CTkButton(parent, text=text, command=cmd, width=w, height=28, corner_radius=8, fg_color=C["tile"],
                             hover_color=C["hover"], border_width=1, border_color=border, text_color=C["text"],
                             font=self.f[13])

    def keycap(self, parent, key, label):
        fr = ctk.CTkFrame(parent, fg_color="transparent")
        k = ctk.CTkLabel(fr, text=key, font=self.f[10], text_color=C["cyan"], fg_color=C["tile"], corner_radius=5,
                         width=26, height=18)
        k.pack(side="left")
        ctk.CTkLabel(fr, text=" " + label, font=self.fn, text_color=C["muted"]).pack(side="left")
        return fr, k

    def _build(self):
        m = ctk.CTkFrame(self.root, fg_color=C["bg"])
        m.pack(fill="both", expand=True, padx=14, pady=(12, 14))
        self.main = m
        # header
        h = ctk.CTkFrame(m, fg_color="transparent")
        h.pack(fill="x")
        self.dot = ctk.CTkFrame(h, width=10, height=10, corner_radius=5, fg_color=C["cyan"])
        self.dot.pack(side="left", padx=(2, 8))
        ctk.CTkLabel(h, text="AUTOCLICKER", font=self.f[15], text_color=C["text"]).pack(side="left")
        self.badge = ctk.CTkLabel(h, text="ГОТОВ", font=self.f[10], width=62, height=20, corner_radius=6,
                                  fg_color=C["tile"], text_color=C["cyan"])
        self.badge.pack(side="left", padx=8)
        self.pin = ctk.CTkButton(h, text="Поверх", width=74, height=26, corner_radius=8, font=self.f[11],
                                 border_width=1, command=self.toggle_top)
        self.pin.pack(side="right")
        # telemetry
        t = ctk.CTkFrame(m, fg_color="transparent")
        t.pack(fill="x", pady=(10, 8))
        t.grid_columnconfigure((0, 1), weight=1, uniform="t")
        self.count_lbl = self._tile(t, 0, "КЛИКИ", C["cyan"])
        self.cps_lbl = self._tile(t, 1, "СКОРОСТЬ", C["violet"])
        # interval card
        ic = self.card(m)
        ic.pack(fill="x")
        r1 = ctk.CTkFrame(ic, fg_color="transparent")
        r1.pack(fill="x", padx=12, pady=(10, 6))
        self.lbl(r1, "ИНТЕРВАЛ").pack(side="left")
        f7, self.kc_pick = self.keycap(r1, "F7", "Точка")
        f7.pack(side="right")
        f6, self.kc_tog = self.keycap(r1, "F6", "Старт")
        f6.pack(side="right", padx=(0, 10))
        r2 = ctk.CTkFrame(ic, fg_color="transparent")
        r2.pack(fill="x", padx=12)
        self.small_btn(r2, "−", lambda: self.step(-1)).pack(side="left")
        self.ent = ctk.CTkEntry(r2, width=78, height=28, corner_radius=8, justify="center", font=self.f[15],
                                fg_color=C["tile"], border_color=C["line"], text_color=C["text"])
        self.ent.pack(side="left", padx=4)
        self.ent.bind("<FocusOut>", lambda e: self.commit_interval())
        self.ent.bind("<MouseWheel>", lambda e: self.step(1 if e.delta > 0 else -1))
        self.small_btn(r2, "+", lambda: self.step(1)).pack(side="left")
        self.unit_seg = Seg(r2, list(UNITS), lambda: self.cfg["unit"], lambda v: self.setc("unit", v), C["violet"], 38)
        self.unit_seg.pack(side="right")
        r3 = ctk.CTkFrame(ic, fg_color="transparent")
        r3.pack(fill="x", padx=10, pady=(8, 10))
        self.chips = {}
        for p in PRESETS:
            b = ctk.CTkButton(r3, text="%d мс" % p, height=24, width=60, corner_radius=12, border_width=1,
                              font=self.f[11], command=lambda p=p: self.preset(p))
            b.pack(side="left", padx=2, fill="x", expand=True)
            self.chips[p] = b
        # quick controls
        qc = self.card(m)
        qc.pack(fill="x", pady=8)
        q1 = ctk.CTkFrame(qc, fg_color="transparent")
        q1.pack(fill="x", padx=12, pady=(10, 4))
        self.lbl(q1, "КНОПКА").pack(side="left")
        self.btn_seg = Seg(q1, list(BTN_SHORT), lambda: {v: k for k, v in BTN_SHORT.items()}[self.cfg["button"]],
                           lambda v: self.setc("button", BTN_SHORT[v]), C["cyan"], 52)
        self.btn_seg.pack(side="right")
        q2 = ctk.CTkFrame(qc, fg_color="transparent")
        q2.pack(fill="x", padx=12, pady=(4, 6))
        self.lbl(q2, "ТИП КЛИКА").pack(side="left")
        self.type_seg = Seg(q2, ["Одинарный", "Двойной"], lambda: self.cfg["click_type"],
                            lambda v: self.setc("click_type", v), C["cyan"], 80)
        self.type_seg.pack(side="right")
        self.adv_btn = ctk.CTkButton(qc, text="Дополнительно  ▾", height=24, fg_color="transparent", anchor="w",
                                     hover_color=C["hover"], text_color=C["muted"], font=self.f[11],
                                     command=self.toggle_adv)
        self.adv_btn.pack(fill="x", padx=6, pady=(0, 6))
        self.adv = ctk.CTkFrame(qc, fg_color="transparent")
        self._build_adv(self.adv)
        # action
        self.go = ctk.CTkButton(m, text="", height=46, corner_radius=12, font=self.f[15], command=self.toggle,
                                border_width=1)
        self.go.pack(fill="x", side="bottom")

    def _tile(self, parent, col, title, accent):
        fr = ctk.CTkFrame(parent, fg_color=C["tile"], corner_radius=10, border_width=1, border_color=C["line"],
                          height=80)
        fr.grid(row=0, column=col, sticky="ew", padx=(0, 4) if col == 0 else (4, 0))
        fr.grid_propagate(False)
        ctk.CTkFrame(fr, width=3, height=50, corner_radius=2, fg_color=accent).place(x=10, rely=0.5, anchor="w")
        self.lbl(fr, title).place(x=22, y=6)
        v = ctk.CTkLabel(fr, text="0", font=self.f[26], text_color=C["text"])
        v.place(x=22, y=30)
        return v

    def _row(self, parent, title):
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(fill="x", padx=12, pady=3)
        self.lbl(r, title).pack(side="left")
        return r

    def _num(self, parent, key, w=64):
        e = ctk.CTkEntry(parent, width=w, height=26, corner_radius=7, justify="center", font=self.fn,
                         fg_color=C["tile"], border_color=C["line"], text_color=C["text"])
        e.insert(0, str(self.cfg[key]))

        def commit(_=None):
            try:
                self.setc(key, max(0, int(e.get())))
            except ValueError:
                e.delete(0, "end")
                e.insert(0, str(self.cfg[key]))
        e.bind("<FocusOut>", commit)
        e.bind("<Return>", commit)
        return e

    def _build_adv(self, a):
        r = self._row(a, "ПОВТОРЫ")
        self.cnt_ent = self._num(r, "count", 70)
        self.cnt_ent.pack(side="right", padx=(6, 0))
        self.mode_seg = Seg(r, ["Бесконечно", "N"], lambda: self.cfg["mode"], lambda v: self.setc("mode", v),
                            C["violet"], 70)
        self.mode_seg.pack(side="right")
        r = self._row(a, "ПОЗИЦИЯ")
        self.pos_seg = Seg(r, ["Курсор", "Точка"], lambda: "Точка" if self.cfg["pos_mode"] == "Точка" else "Курсор",
                           lambda v: self.setc("pos_mode", "Точка" if v == "Точка" else "Текущая позиция"),
                           C["violet"], 56)
        self.pos_seg.pack(side="right")
        r = self._row(a, "ТОЧКА X / Y")
        self.small_btn(r, "Выбрать", self.pick_click, 70).pack(side="right", padx=(6, 0))
        self.y_ent = self._num(r, "y", 56)
        self.y_ent.pack(side="right", padx=(4, 0))
        self.x_ent = self._num(r, "x", 56)
        self.x_ent.pack(side="right")
        r = self._row(a, "РАЗБРОС, мс")
        self.jit_ent = self._num(r, "jitter_ms", 56)
        self.jit_ent.pack(side="right", padx=(6, 0))
        self.jit_sw = ctk.CTkSwitch(r, text="", width=40, progress_color=C["violet"],
                                    command=lambda: self.setc("jitter", bool(self.jit_sw.get())))
        self.jit_sw.pack(side="right")
        r = self._row(a, "ДЕЙСТВИЕ")
        self.key_btn = self.small_btn(r, "", lambda: self.bind("key"), 70)
        self.key_btn.pack(side="right", padx=(6, 0))
        self.act_seg = Seg(r, ["Мышь", "Клавиша"], lambda: self.cfg["action"], lambda v: self.setc("action", v),
                           C["violet"], 64)
        self.act_seg.pack(side="right")
        r = self._row(a, "ГОРЯЧИЕ КЛАВИШИ")
        self.hk_pick_btn = self.small_btn(r, "", lambda: self.bind("hk_pick"), 70)
        self.hk_pick_btn.pack(side="right", padx=(6, 0))
        self.hk_tog_btn = self.small_btn(r, "", lambda: self.bind("hk_toggle"), 70)
        self.hk_tog_btn.pack(side="right")
        ctk.CTkFrame(a, height=6, fg_color="transparent").pack()

    # ---------- state ----------
    def setc(self, k, v):
        self.cfg[k] = v
        self.save()
        self.refresh_all()

    def save(self):
        try:
            os.makedirs(APPDIR, exist_ok=True)
            with open(CFG, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def interval_ms(self):
        return max(1, self.cfg["interval"]) * UNITS.get(self.cfg["unit"], 1)

    def refresh_all(self):
        ms = self.interval_ms()
        cps = 1000.0 / ms
        self.cps_lbl.configure(text=("%d CPS" % round(cps)) if cps >= 10 else ("%.1f CPS" % cps) if cps >= 0.1 else ("%.0f/мин" % (cps * 60)))
        if self.root.focus_get() is not self.ent._entry:
            self.ent.delete(0, "end")
            self.ent.insert(0, str(self.cfg["interval"]))
        for p, b in self.chips.items():
            on = self.cfg["unit"] == "мс" and self.cfg["interval"] == p
            b.configure(fg_color=C["tile"], hover_color=C["hover"], border_color=C["cyan"] if on else C["line"],
                        text_color=C["cyan"] if on else C["muted"])
        for s in (self.unit_seg, self.btn_seg, self.type_seg, self.mode_seg, self.pos_seg, self.act_seg):
            s.refresh()
        for e, k in ((self.x_ent, "x"), (self.y_ent, "y"), (self.cnt_ent, "count"), (self.jit_ent, "jitter_ms")):
            if self.root.focus_get() is not e._entry:
                e.delete(0, "end")
                e.insert(0, str(self.cfg[k]))
        self.jit_sw.select() if self.cfg["jitter"] else self.jit_sw.deselect()
        wait = "…"
        self.key_btn.configure(text=wait if self.binding == "key" else pretty_key(self.cfg["key"]))
        self.hk_tog_btn.configure(text=wait if self.binding == "hk_toggle" else "Старт: " + pretty_key(self.cfg["hk_toggle"]))
        self.hk_pick_btn.configure(text=wait if self.binding == "hk_pick" else "Точка: " + pretty_key(self.cfg["hk_pick"]))
        self.kc_tog.configure(text=pretty_key(self.cfg["hk_toggle"]))
        self.kc_pick.configure(text=pretty_key(self.cfg["hk_pick"]))
        self.update_run()

    def update_run(self):
        k = pretty_key(self.cfg["hk_toggle"])
        if self.running:
            self.go.configure(text="■  ОСТАНОВИТЬ   [%s]" % k, fg_color="#2A0F1A", hover_color="#3A1424",
                              border_color=C["stop"], text_color=C["stop"])
            self.badge.configure(text="АКТИВЕН", text_color=C["run"])
            self.dot.configure(fg_color=C["run"])
        else:
            self.go.configure(text="▶  ЗАПУСТИТЬ   [%s]" % k, fg_color="#0B2A33", hover_color="#0F3844",
                              border_color=C["cyan"], text_color=C["cyan"])
            self.badge.configure(text="ГОТОВ", text_color=C["cyan"])
            self.dot.configure(fg_color=C["cyan"])
        self.count_lbl.configure(text="{:,}".format(self.count).replace(",", " "))

    def commit_interval(self):
        try:
            v = int(self.ent.get())
            self.cfg["interval"] = max(1, min(10_000_000, v))
        except ValueError:
            pass
        self.root.focus_set()
        self.setc("interval", self.cfg["interval"])

    def step(self, d):
        v = self.cfg["interval"]
        inc = 1 if v < 20 else 5 if v < 100 else 10 if v < 1000 else 100
        self.setc("interval", max(1, min(10_000_000, v + d * inc)))

    def preset(self, p):
        self.cfg["unit"] = "мс"
        self.setc("interval", p)

    def toggle_top(self):
        self.setc("topmost", not self.cfg["topmost"])
        self.apply_top()

    def apply_top(self):
        on = self.cfg["topmost"]
        self.root.attributes("-topmost", on)
        self.pin.configure(fg_color="#1A1433" if on else C["tile"], hover_color=C["hover"],
                           border_color=C["violet"] if on else C["line"], text_color=C["violet"] if on else C["muted"],
                           text="Поверх" if on else "Не поверх")

    def toggle_adv(self):
        self.adv_open = not self.adv_open
        if self.adv_open:
            self.adv.pack(fill="x")
        else:
            self.adv.pack_forget()
        self.adv_btn.configure(text="Дополнительно  ▴" if self.adv_open else "Дополнительно  ▾")
        self.resize()

    def resize(self):
        self.root.update_idletasks()
        w = 420
        h = self.main.winfo_reqheight() + 30
        s = self.root._get_window_scaling() if hasattr(self.root, "_get_window_scaling") else 1.0
        self.root.geometry("%dx%d" % (w, int(h / s)))

    # ---------- input ----------
    def ui(self, fn):
        self.q.put(fn)

    def pump(self):
        try:
            while True:
                self.q.get_nowait()()
        except queue.Empty:
            pass
        except Exception:
            pass
        self.root.after(30, self.pump)

    def bind(self, what):
        self.binding = what
        self.refresh_all()

    def on_key(self, k):
        n = key_name(k)
        if not n:
            return
        if self.binding:
            what, self.binding = self.binding, None
            if what != "key" and n == "esc":
                self.ui(self.refresh_all)
            else:
                self.ui(lambda: self.setc(what, n))
            return
        if self.running and self.cfg["action"] == "Клавиша" and n == self.cfg["key"]:
            return
        if n == self.cfg["hk_toggle"]:
            self.ui(self.toggle)
        elif n == self.cfg["hk_pick"]:
            self.ui(self.set_point)

    def set_point(self):
        x, y = self.mc.position
        self.cfg.update(x=int(x), y=int(y))
        self.setc("pos_mode", "Точка")

    def pick_click(self):
        def on_click(x, y, _b, pressed):
            if pressed:
                self.ui(lambda: (self.cfg.update(x=int(x), y=int(y)), self.setc("pos_mode", "Точка")))
                return False

        def arm():
            l = mouse.Listener(on_click=on_click)
            l.daemon = True
            l.start()
        self.root.after(200, arm)

    # ---------- run ----------
    def toggle(self):
        self.session += 1
        if self.running:
            self.running = False
            self.update_run()
            return
        self.running, self.count = True, 0
        threading.Thread(target=self.worker, args=(self.session, dict(self.cfg)), daemon=True).start()
        self.update_run()

    def worker(self, sid, p):
        last = 0
        while self.running and self.session == sid:
            try:
                if p["action"] == "Клавиша":
                    key = name_to_key(p["key"] or "space")
                    self.kc.press(key)
                    self.kc.release(key)
                else:
                    if p["pos_mode"] == "Точка":
                        self.mc.position = (int(p["x"]), int(p["y"]))
                    self.mc.click(BTN.get(p["button"], mouse.Button.left), 2 if p["click_type"] == "Двойной" else 1)
            except Exception:
                pass
            self.count += 1
            now = time.perf_counter()
            if now - last > 0.05:
                last = now
                self.ui(self.update_run)
            if p["mode"] == "N" and self.count >= max(1, p["count"]):
                break
            base = max(1, p["interval"]) * UNITS.get(p["unit"], 1)
            if p["jitter"] and p["jitter_ms"]:
                j = abs(p["jitter_ms"])
                base += random.randint(-j, j)
            end = time.perf_counter() + max(1, base) / 1000.0
            while self.running and self.session == sid and time.perf_counter() < end:
                time.sleep(min(0.01, max(0.0, end - time.perf_counter())))
        if self.session == sid:
            self.running = False
        self.ui(self.update_run)

    def close(self):
        self.running = False
        self.session += 1
        try:
            self.kl.stop()
        except Exception:
            pass
        self.save()
        self.root.destroy()


def main():
    root = ctk.CTk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
