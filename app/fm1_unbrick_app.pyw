"""FM-1 Unbrick - a one-window Windows app around MvaveFM1Unbricker's
fm1_transporter_recover.py (Raspberry Pi Pico as the FM-1 Transporter).

Each button runs one command of the tool and shows its output. Nothing is ever
written to the FM-1 except by the "Write" button (V15 or V16, whichever matches the
FM-1's own boot code), after a typed WRITE.
"""
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser

if len(sys.argv) > 1 and sys.argv[1] == "--tool":
    # The installed .exe runs the recovery tool in-process when called with --tool.
    import io
    from pathlib import Path
    # Always UTF-8 (the app reads it as UTF-8); never crash on odd characters.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001  (None in a windowed build, or not reconfigurable)
        sys.stdout = io.TextIOWrapper(os.fdopen(1, "wb", 0), encoding="utf-8",
                                      errors="replace", line_buffering=True,
                                      write_through=True)
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        sys.stderr = sys.stdout
    if not getattr(sys, "frozen", False):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vendor"
                               / "MvaveFM1Unbricker"))
    import fm1_transporter_recover as _tool
    sys.exit(_tool.main(sys.argv[2:]))

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

try:  # sharp text and correct sizes on scaled Windows displays
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

FROZEN = getattr(sys, "frozen", False)

DATA = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents" / "FM-1 Unbrick"
if FROZEN:
    # Installed build: the recovery tool is bundled inside the .exe.
    TOOL_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    # From source: the vendored MvaveFM1Unbricker next to this folder.
    TOOL_DIR = Path(__file__).resolve().parent.parent / "vendor" / "MvaveFM1Unbricker"
TOOL = TOOL_DIR / "fm1_transporter_recover.py"
# Not shipped (M-VAVE's firmware, JieLi's loader): fetched and checked by "Prepare".
UF2 = DATA / "fm1_transporter.uf2"
JL_DIR = DATA / "jl-uboot-tool"
DEFAULT_V15 = DATA / "V15-FM-1.fwsc"
DEFAULT_V16 = DATA / "V16-FM-1.fwsc"
BACKUPS = DATA / "backups"
LOGS = DATA / "logs"
WORK_DIR = DATA
V15_SHA = "db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a"
V15_URL = "https://github.com/Quixotic7/FM1Backups/raw/HEAD/V15-FM-1.fwsc"
V16_SHA = "d017fb65e70aca97ee29d944470c3515a74581df5c0576bf70de917c7b2b61d5"
V16_URL = "https://github.com/Quixotic7/FM1Backups/raw/HEAD/V16-FM-1.fwsc"
# The FM-1's own boot code (0x0000-0x3FFF): it decides V15 or V16. It is written only to put
# the stock V15 boot code back over a foreign one (m-bootloader), when the user agrees.
HEAD_SHA = {
    "d9f43191777656de01c7bed4f9e9ba2e34e94832c5d2ed02c3fc7ab7a6d9bd67": "V15",
    "8f5228c2d6ea2068838ef4916f946bea877d14b07e6cfca49e41957f4c7b234f": "V16",
}
# sha256 of the Pico firmware this version builds in Prepare (FM1_BSR build fm1bsr-2:
# V16 and the stock boot code).
UF2_SHA = "dd6a58d3913e1f42234bfc5b033e4f6dc6f7eadf87f372efb45526876459b0fe"
REPO_URL = "https://github.com/Swamp82/FM1_BSR"
SPONSOR_URL = "https://github.com/sponsors/Swamp82"

# The console python next to pythonw, so the child has a real stdout.
PY = Path(sys.executable)
if PY.name.lower() == "pythonw.exe":
    PY = PY.with_name("python.exe")

GREEN, WHITE, BLACK, RED = "#1f9d55", "#d9d9d9", "#222222", "#d33"
BG, PANEL, FG, MUTED, ACCENT = "#f4f1ea", "#ffffff", "#1d1d1b", "#6b6b66", "#1f6f4a"

MILESTONES = [
    ("ACK", "FM-1 answered the key"),
    ("UBOOT READY", "FM-1 is in recovery mode"),
    ("980F", "Chip key 980F confirmed"),
    ("identical", "Backup reads match"),
    ("DRY RUN", "Dry run finished: nothing written"),
    ("sectors written", "Firmware written"),
]

STEPS = [
    ("0  Prepare (first time only)",
     "Downloads the official V15 and V16 firmware (from Quixotic7/FM1Backups) and JieLi's loader "
     "(from kagaimiq/jl-uboot-tool), checks their fingerprints and builds the Pico firmware. "
     "Needs internet once."),
    ("1  Flash the board",
     "Pick your board above the wiring picture. Unplug it, hold its BOOT/BOOTSEL button, "
     "plug it into this PC (a drive RPI-RP2 appears), then click the button. Only needed "
     "once: the board keeps this firmware. Any RP2040 board works - NOT a Pico 2 (RP2350)."),
    ("2  Wire it",
     "FM-1 switched OFF. Wire it exactly as the picture shows for your board: GP0 -> D+ "
     "(green), GP1 -> D- (white), GND -> GND (black). Red 5 V wire: NOT connected, tape it "
     "off. Charge the FM-1 battery first - it runs on its own battery."),
    ("3  Connect the FM-1",
     "Click the button, THEN switch the FM-1 on. Wait for 'UBOOT READY' and chip key 980F. "
     "No answer? Switch the FM-1 off and on again while it waits."),
    ("4  Back up",
     "Reads the whole 1 MB flash twice and checks both reads match. Keep this file: it is "
     "your FM-1's own data."),
    ("5  Dry run",
     "The backup shows which boot code your FM-1 has: V15 or V16. The app then uses the "
     "matching official firmware (V16 boot code + V15 firmware = black screen). Compares it "
     "with your backup and shows what would be written. Writes nothing."),
    ("6  Write V15 / V16",
     "Writes only the firmware sectors (V15: up to 143, V16: up to 165), checks each one, "
     "then reads everything back. About a minute. Do not touch the wires or the switch. "
     "Foreign boot code (e.g. m-bootloader): if you agree, the stock V15 boot code is put "
     "back too (4 more sectors, written last)."),
    ("7  Finish",
     "Switch the FM-1 off, remove the three wires, switch it on. It should boot the "
     "firmware that was written. Later updates: the normal way, on a full battery."),
]

# Supported Transporter boards (any RP2040; NOT the RP2350 / Pico 2).
# Coordinates are in the 430 x 268 wiring canvas; wires are hand-routed so they never cross.
SIG = {  # signal: (cable label, wire colour, outline, colour name)
    "D+": ("D+ A6", GREEN, GREEN, "green"),
    "D-": ("D- A7", "#f2f2f2", "#777777", "white"),
    "GND": ("GND", BLACK, BLACK, "black"),
}
CABLE_Y = (60, 100, 140, 180)
BOARDS = {
    "Raspberry Pi Pico / Pico W": dict(
        status="Tested on real hardware.",
        board=(290, 30, 420, 240), usb=(333, 14, 377, 32), usb_label=(328, 22),
        name=(372, 200, "Raspberry\nPi Pico\n(top view)"),
        left=[52 + 18 * i for i in range(10)], right=[52 + 18 * i for i in range(10)],
        padx=(298, 412),
        order=["D+", "D-", "GND"], vbus_text=True,
        wires={  # signal: (points after the cable end, side, row, pad label)
            "D+": ([214, 60, 214, 52], "L", 0, "pin 1  GP0"),
            "D-": ([232, 100, 232, 70], "L", 1, "pin 2  GP1"),
            "GND": ([250, 140, 250, 88], "L", 2, "pin 3  GND"),
        },
        note="Only this way round works: D+ -> pin 1, D- -> pin 2",
        boot="Hold BOOTSEL while plugging the Pico in (a drive RPI-RP2 appears)."),
    "Seeed XIAO RP2040": dict(
        status="The board the original Unbricker tool was built and tested on.",
        board=(280, 40, 400, 206), usb=(320, 28, 360, 42), usb_label=None,
        name=(340, 130, "XIAO\nRP2040\n(top view)"),
        left=[60 + 22 * i for i in range(7)], right=[60 + 22 * i for i in range(7)],
        padx=(288, 392),
        order=["GND", "D+", "D-"], vbus_text=False,
        wires={
            "GND": ([240, 60, 240, 12, 420, 12, 420, 82], "R", 1, "GND"),
            "D+": ([215, 100, 215, 192], "L", 6, "D6"),
            "D-": ([185, 140, 185, 226, 420, 226, 420, 192], "R", 6, "D7"),
        },
        note="D6 = GP0, D7 = GP1: the two pins farthest from the USB",
        boot="Hold the B (BOOT) button while plugging the XIAO in (a drive RPI-RP2 appears)."),
    "Waveshare RP2040-Zero": dict(
        status="Same chip and firmware: should work, not tested yet. Check the labels on your "
               "board.",
        board=(280, 36, 400, 236), usb=(320, 24, 360, 38), usb_label=None,
        name=(340, 150, "RP2040\nZero\n(top view)"),
        left=[56 + 20 * i for i in range(9)], right=[56 + 20 * i for i in range(9)],
        padx=(288, 392),
        order=["D-", "D+", "GND"], vbus_text=True,
        wires={
            "D-": ([215, 60, 215, 8, 426, 8, 426, 76], "R", 1, "GP1"),
            "D+": ([230, 100, 230, 16, 418, 16, 418, 56], "R", 0, "GP0"),
            "GND": ([250, 140, 250, 76], "L", 1, "GND"),
        },
        note="GND: 2nd pin, 5V side. GP0/GP1: top pins, other side",
        boot="Hold BOOT while plugging the RP2040-Zero in (a drive RPI-RP2 appears)."),
}
DEFAULT_BOARD = "Raspberry Pi Pico / Pico W"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FM-1 Unbrick  -  Raspberry Pi Pico")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1400, int(sw * 0.92)), min(900, int(sh * 0.85))
        self.geometry("%dx%d+%d+%d" % (w, h, (sw - w) // 2, max(0, (sh - h) // 3)))
        self.minsize(900, 600)
        self.configure(bg=BG)
        self.proc = None
        self.v15 = DEFAULT_V15 if DEFAULT_V15.exists() else None
        self.v16 = DEFAULT_V16 if DEFAULT_V16.exists() else None
        self.last_dump = self.newest_dump()
        self.dry_ok = False
        self.board_old = None       # True: the board runs the original (V15-only) firmware
        self.board_head = None      # True: the board can write the stock boot code (fm1bsr-2)
        self.fix_head = False       # the user agreed to put the stock V15 boot code back
        self.after_prepare = None   # called after a successful Prepare
        self.build()
        self.refresh()
        self.preflight()

    # ---------------------------------------------------------------- layout
    def build(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("TButton", padding=(6, 6), font=("Segoe UI", 10))
        st.configure("Go.TButton", font=("Segoe UI", 10, "bold"))
        st.configure("Danger.TButton", font=("Segoe UI", 10, "bold"), foreground="#a11")

        head = tk.Frame(self, bg=ACCENT)
        head.pack(fill="x")
        tk.Label(head, text="Bring a dead FM-1 back with a Raspberry Pi Pico",
                 bg=ACCENT, fg="white", font=("Segoe UI", 15, "bold")).pack(
            side="left", padx=16, pady=10)
        for text, url in [("\u2764 Sponsor", SPONSOR_URL), ("GitHub", REPO_URL)]:
            lb = tk.Label(head, text=text, bg="white" if "Sponsor" in text else ACCENT,
                          fg="#bf3989" if "Sponsor" in text else "white",
                          font=("Segoe UI", 10, "bold"), padx=12, pady=4, cursor="hand2")
            lb.pack(side="right", padx=(0, 12))
            lb.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(2, weight=1)
        left.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        # wiring drawing
        card = tk.Frame(left, bg=PANEL, highlightbackground="#ddd8cc", highlightthickness=1)
        card.pack(fill="x")
        top = tk.Frame(card, bg=PANEL)
        top.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(top, text="Wiring", bg=PANEL, fg=FG,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.board_var = tk.StringVar(value=self.load_board())
        cb = ttk.Combobox(top, textvariable=self.board_var, values=list(BOARDS),
                          state="readonly", width=28)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self.board_changed())
        tk.Label(top, text="Board:", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="right", padx=(0, 4))
        self.board_status = tk.Label(card, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 9),
                                     anchor="w", justify="left", wraplength=420)
        self.board_status.pack(fill="x", padx=10)
        self.cv_scale = max(1.0, float(self.tk.call("tk", "scaling")) / 1.3333)
        f = self.cv_scale
        self.cv = cv = tk.Canvas(card, width=int(430 * f), height=int(268 * f), bg=PANEL,
                                 highlightthickness=0)
        cv.pack(padx=6, pady=6)
        self.redraw_wiring()

        # steps
        outer = tk.Frame(left, bg=PANEL, highlightbackground="#ddd8cc", highlightthickness=1)
        outer.pack(fill="both", expand=True, pady=(10, 0))
        scv = tk.Canvas(outer, bg=PANEL, highlightthickness=0, width=440)
        ssb = ttk.Scrollbar(outer, command=scv.yview)
        scv.configure(yscrollcommand=ssb.set)
        ssb.pack(side="right", fill="y")
        scv.pack(side="left", fill="both", expand=True)
        sc = tk.Frame(scv, bg=PANEL)
        scv.create_window((0, 0), window=sc, anchor="nw")
        sc.bind("<Configure>", lambda e: scv.configure(scrollregion=scv.bbox("all")))
        scv.bind_all("<MouseWheel>", lambda e: scv.yview_scroll(-e.delta // 120, "units")
                     if str(e.widget).startswith(str(scv)) else None)
        self.step_labels = []
        for title, text in STEPS:
            f = tk.Frame(sc, bg=PANEL)
            f.pack(fill="x", padx=10, pady=(6, 0))
            t = tk.Label(f, text=title, bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"),
                         anchor="w")
            t.pack(fill="x")
            tk.Label(f, text=text, bg=PANEL, fg=MUTED, font=("Segoe UI", 9),
                     wraplength=420, justify="left", anchor="w").pack(fill="x")
            self.step_labels.append(t)

        # buttons
        bar = tk.Frame(right, bg=BG)
        bar.grid(row=0, column=0, sticky="ew")
        self.btns = {}
        for key, label, style, cmd in [
            ("prep", "0  Prepare", "TButton", self.do_prepare),
            ("flash", "1  Flash board", "TButton", self.do_flash),
            ("info", "3  Connect FM-1", "Go.TButton", self.do_info),
            ("dump", "4  Back up", "TButton", self.do_dump),
            ("dry", "5  Dry run", "TButton", self.do_dry),
            ("write", "6  Write firmware", "Danger.TButton", self.do_write),
        ]:
            b = ttk.Button(bar, text=label, style=style, command=cmd)
            b.pack(side="left", padx=(0, 6), pady=(0, 4))
            self.btns[key] = b
        bar2 = tk.Frame(right, bg=BG)
        bar2.grid(row=4, column=0, sticky="w", pady=(6, 0))
        ttk.Button(bar2, text="Re-key", command=self.do_rekey).pack(side="left", padx=(0, 6))
        self.stop_btn = ttk.Button(bar2, text="Stop", command=self.stop)
        self.stop_btn.pack(side="left")

        # status line
        info = tk.Frame(right, bg=BG)
        info.grid(row=1, column=0, sticky="ew", pady=(8, 6))
        self.status = tk.Label(info, text="", bg=BG, fg=FG, font=("Segoe UI", 10, "bold"),
                               anchor="w")
        self.status.pack(fill="x")
        self.files = tk.Label(info, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9),
                              anchor="w", justify="left")
        self.files.pack(fill="x")
        ttk.Button(info, text="Choose firmware file...", command=self.pick_v15).pack(
            anchor="w", pady=(4, 0))

        # log
        logf = tk.Frame(right, bg=PANEL, highlightbackground="#ddd8cc", highlightthickness=1)
        logf.grid(row=2, column=0, sticky="nsew")
        self.log = tk.Text(logf, bg="#16181a", fg="#e6e6e6", insertbackground="white",
                           font=("Consolas", 10), wrap="word", relief="flat")
        sb = ttk.Scrollbar(logf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("good", foreground="#6fdc8c")
        self.log.tag_configure("bad", foreground="#ff7b72")
        self.log.tag_configure("warn", foreground="#f2cc60")
        self.log.tag_configure("me", foreground="#79c0ff")
        self.progress = ttk.Progressbar(right, mode="determinate", maximum=100)
        self.progress.grid(row=3, column=0, sticky="ew", pady=(6, 0))

    def load_board(self):
        try:
            import json
            b = json.loads((DATA / "settings.json").read_text()).get("board")
            if b in BOARDS:
                return b
        except Exception:  # noqa: BLE001
            pass
        return DEFAULT_BOARD

    def board_changed(self):
        try:
            import json
            DATA.mkdir(parents=True, exist_ok=True)
            (DATA / "settings.json").write_text(json.dumps({"board": self.board_var.get()}))
        except Exception:  # noqa: BLE001
            pass
        self.redraw_wiring()

    def redraw_wiring(self):
        b = BOARDS.get(self.board_var.get(), BOARDS[DEFAULT_BOARD])
        self.board_status.configure(text=b["status"])
        self.cv.delete("all")
        self.draw_wiring(self.cv, b)
        self.cv.scale("all", 0, 0, self.cv_scale, self.cv_scale)

    def draw_wiring(self, cv, b):
        """Hand-routed, non-crossing wires: FM-1 USB-C contacts (left) -> board pads."""
        F = ("Segoe UI", 9, "bold")
        f = ("Segoe UI", 8)
        cv.create_text(70, 34, text="FM-1 USB-C cable", fill=FG, font=F)
        cv.create_rectangle(20, 54, 120, 200, fill="#2b2b2b", outline="#111", width=2)
        x0, y0, x1, y1 = b["board"]
        cv.create_rectangle(x0, y0, x1, y1, fill="#2e7d4f", outline="#1d5234", width=2)
        cv.create_rectangle(*b["usb"], fill="#bfbfbf", outline="#777")
        if b["usb_label"]:
            cv.create_text(*b["usb_label"], text="USB to PC", anchor="e", fill=MUTED, font=f)
        else:  # top wires run above the board: label the USB from inside
            ux = (b["usb"][0] + b["usb"][2]) / 2
            cv.create_text(ux, y0 + 10, text="USB to PC", fill="#cfe8d8", font=f)
        nx, ny, nt = b["name"]
        cv.create_text(nx, ny, text=nt, fill="white", font=("Segoe UI", 9, "bold"),
                       justify="center")
        lx, rx = b["padx"]
        for y in b["left"]:
            cv.create_oval(lx - 4, y - 4, lx + 4, y + 4, fill="#d9c27a", outline="")
        for y in b["right"]:
            cv.create_oval(rx - 4, y - 4, rx + 4, y + 4, fill="#d9c27a", outline="")
        cable = dict(zip(b["order"], CABLE_Y))
        for sig in b["order"]:
            label, col, edge, cname = SIG[sig]
            yc = cable[sig]
            pts, side, row, padlabel = b["wires"][sig]
            px, py = (lx, b["left"][row]) if side == "L" else (rx, b["right"][row])
            full = [120, yc] + pts + [px, py]
            cv.create_text(30, yc, text=label, anchor="w", fill="white", font=F)
            cv.create_line(*full, fill=edge, width=7, joinstyle="round")
            cv.create_line(*full, fill=col, width=4, joinstyle="round")
            cv.create_text(126, yc - 11, text="%s  (%s)" % (sig, cname), anchor="w",
                           fill=FG, font=F)
            cv.create_oval(px - 6, py - 6, px + 6, py + 6, fill="#ffd54a", outline="#a07800",
                           width=2)
            if side == "L":
                cv.create_text(px + 10, py, text=padlabel, anchor="w", fill="white",
                               font=("Segoe UI", 8, "bold"))
            else:
                cv.create_text(px - 10, py, text=padlabel, anchor="e", fill="white",
                               font=("Segoe UI", 8, "bold"))
        # 5 V: not connected
        yv = CABLE_Y[3]
        cv.create_text(30, yv, text="5V VBUS", anchor="w", fill="#ff9b9b", font=F)
        cv.create_line(120, yv, 150, yv, fill=RED, width=4)
        cv.create_rectangle(148, yv - 8, 164, yv + 8, fill="#e0d6a8", outline="#a59a6a")
        if not b["vbus_text"]:  # no room outside: say it inside the cable block
            cv.create_text(30, yv + 13, text="not connected", anchor="w", fill="#ff9b9b",
                           font=f)
        if b["vbus_text"]:
            cv.create_text(170, yv - 6, text="NOT connected", anchor="w", fill=RED, font=F)
            cv.create_text(170, yv + 10, text="(tape it off)", anchor="w", fill=RED, font=f)
        cv.create_text(20, 258, text=b["note"], anchor="w", fill=FG, font=F)

    # --------------------------------------------------------------- helpers
    def newest_dump(self):
        if not BACKUPS.exists():
            return None
        bins = sorted(BACKUPS.rglob("*.bin"), key=lambda p: p.stat().st_mtime)
        bins = [b for b in bins if b.stat().st_size == 1 << 20]
        return bins[-1] if bins else None

    def refresh(self):
        kind = self.target()
        self.files.configure(text="V15 file:  %s\nV16 file:  %s\nBackup:    %s%s" % (
            self.v15 or "not chosen", self.v16 or "not downloaded (step 0)",
            self.last_dump or "none yet (step 4)",
            "\nThis FM-1 has %s boot code: steps 5 and 6 use %s." % (kind, kind)
            if kind else "\nThis FM-1 has foreign boot code: steps 5 and 6 use V15%s." % (
                " and put the stock boot code back" if self.fix_head else "")
            if self.last_dump else ""))
        self.btns["write"].configure(text="6  Write %s" % (
            kind or ("V15 + boot code" if self.fix_head and self.foreign_head() else "V15")
            if self.last_dump else "firmware"))
        busy = self.proc is not None
        for k, b in self.btns.items():
            b.state(["disabled"] if busy else ["!disabled"])
        if not busy:
            if not UF2.exists():
                self.btns["flash"].state(["disabled"])
            if not self.package():
                self.btns["dry"].state(["disabled"])
                self.btns["write"].state(["disabled"])
            if not self.last_dump:
                self.btns["dry"].state(["disabled"])
                self.btns["write"].state(["disabled"])
            if not self.dry_ok:
                self.btns["write"].state(["disabled"])
        self.stop_btn.state(["!disabled"] if busy else ["disabled"])

    @staticmethod
    def head_kind(path):
        """'V15', 'V16' or None: the boot code in a full backup."""
        if not path:
            return None
        import hashlib
        try:
            with open(path, "rb") as f:
                head = f.read(0x4000)
        except OSError:
            return None
        return HEAD_SHA.get(hashlib.sha256(head).hexdigest())

    def target(self):
        """Which official firmware fits the FM-1 in the newest backup."""
        return self.head_kind(self.last_dump)

    def foreign_head(self):
        """The newest backup has boot code that is neither stock V15 nor V16."""
        return bool(self.last_dump) and self.target() is None

    def needs_board_update(self):
        if self.target() == "V16":
            return bool(self.board_old)
        if self.fix_head and self.foreign_head():
            return self.board_head is False
        return False

    def offer_head_fix(self):
        if messagebox.askyesno(
                "Foreign boot code",
                "This FM-1's boot code (0x0000-0x3FFF) is neither the stock V15 nor the "
                "stock V16 one. It was probably replaced by M-Flasher (m-bootloader) or "
                "custom firmware. With foreign boot code the official firmware may not "
                "start: a black screen.\n\n"
                "Put the stock V15 boot code back in steps 5 and 6? Only the 4 boot code "
                "sectors are added, written last and checked. Your backup keeps the old "
                "boot code. If it is m-bootloader, its recovery menu (PLAY at power-on) is "
                "gone afterwards; M-Flasher can install it again later.\n\n"
                "Restore the stock boot code?", parent=self):
            self.fix_head = True
            self.say("Steps 5 and 6 will also put the stock V15 boot code back.", "warn")
            if self.needs_board_update():
                self.after(200, self.offer_board_update)
        else:
            self.fix_head = False
            self.say("Boot code left as it is: steps 5 and 6 only write the V15 firmware "
                     "area.", "warn")
        self.refresh()

    def package(self):
        """The .fwsc for steps 5/6: V16 for a V16-boot-code FM-1, else V15."""
        return self.v16 if self.target() == "V16" else self.v15

    @staticmethod
    def uf2_current():
        if not UF2.exists():
            return False
        import hashlib
        return hashlib.sha256(UF2.read_bytes()).hexdigest() == UF2_SHA

    def check_uf2(self):
        """After an update from an older version: redo Prepare by itself (the new Pico
        firmware can also write V16; the board itself is updated when a V16 FM-1 needs it)."""
        if UF2.exists() and (not self.uf2_current() or not DEFAULT_V16.exists()):
            self.say("Updated app: preparing the new files (V16 firmware, new Pico firmware). "
                     "Needs internet once.", "warn")
            self.after(300, self.do_prepare)
            return True
        return False

    def offer_board_update(self):
        """The FM-1 needs V16 or the stock boot code, but the board runs older firmware:
        update it in place (1200-baud touch reboots it into BOOTSEL: no button)."""
        why = ("This FM-1 has V16 boot code, so it needs the official V16 firmware.\n\n"
               "Your board still runs older firmware that can only write V15. "
               if self.target() == "V16" else
               "To put the stock boot code back, the board needs newer firmware than it "
               "runs now. ")
        if not messagebox.askyesno(
                "Update the board firmware",
                why + "Update the board now? It takes about 20 seconds.\n\n"
                "1. Switch the FM-1 OFF (the wires can stay connected).\n"
                "2. Leave the board plugged into this PC: it restarts by itself, "
                "no button needed.\n\nUpdate now?", parent=self):
            self.say("Board not updated: steps 5/6 cannot do this with the old board firmware.",
                     "warn")
            return
        if not self.uf2_current():
            self.after_prepare = self.flash_board_update
            self.do_prepare()
        else:
            self.flash_board_update()

    def flash_board_update(self):
        def done():
            self.board_old = False
            self.board_head = True
            self.say("Board updated. Now click '5  Dry run' and switch the FM-1 ON while it "
                     "waits (your backup stays valid).", "good")
            messagebox.showinfo("Board updated", "The board now runs the new firmware.\n\n"
                                "Click '5  Dry run', then switch the FM-1 ON while it waits.")
        self.run(["flash-xiao", str(UF2)], "Update the board", on_done=done)

    def say(self, text, tag="me"):
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")

    def set_status(self, text, color=FG):
        self.status.configure(text=text, fg=color)

    def preflight(self):
        ok = True
        for p, what in ([] if FROZEN else [(TOOL, "the recovery tool")]):
            if not p.exists():
                self.say("Missing %s: %s" % (what, p), "bad")
                ok = False
        try:
            import serial  # noqa: F401
        except ImportError:
            self.say("pyserial is not installed. Run:  python -m pip install --user pyserial",
                     "bad")
            ok = False
        if ok and not (UF2.exists() and self.v15 and self.v16):
            self.say("First time, or new version? Click '0  Prepare' (needs internet once).",
                     "warn")
        auto = self.check_uf2()
        self.say("FM-1 Unbrick ready. Python %s" % sys.version.split()[0], "me")
        self.say("Backups go to: %s" % BACKUPS, "me")
        self.check_v15()
        if self.target():
            self.say("Newest backup: this FM-1 has %s boot code, so steps 5 and 6 use the "
                     "official %s." % (self.target(), self.target()), "me")
        if not auto:
            self.set_status("Ready. Start at step 1 if the Pico is new, otherwise step 3."
                            if ok else "Something is missing - see the log.",
                            FG if ok else "#a11")

    def check_v15(self):
        import hashlib
        for name, path, want in (("V15", self.v15, V15_SHA), ("V16", self.v16, V16_SHA)):
            if not path:
                continue
            h = hashlib.sha256(Path(path).read_bytes()).hexdigest()
            if h == want:
                self.say("%s file checked: official %s (sha256 %s...)" % (name, name, h[:16]),
                         "good")
            else:
                self.say("WARNING: %s is NOT the official %s (sha256 %s...). The tool will "
                         "refuse it; choose the right file." % (Path(path).name, name, h[:16]),
                         "bad")

    def pick_v15(self):
        p = filedialog.askopenfilename(title="Choose the official V15 or V16 FM-1 .fwsc",
                                       filetypes=[("FM-1 firmware", "*.fwsc"), ("All", "*.*")])
        if p:
            import hashlib
            h = hashlib.sha256(Path(p).read_bytes()).hexdigest()
            if h == V16_SHA:
                self.v16 = Path(p)
            else:
                self.v15 = Path(p)
            self.dry_ok = False
            self.check_v15()
            self.refresh()

    # ------------------------------------------------------------- commands
    def run(self, args, title, on_done=None, wait=None):
        if self.proc:
            return
        for d in (DATA, BACKUPS, LOGS):
            d.mkdir(parents=True, exist_ok=True)
        if FROZEN:
            cmd = [sys.executable, "--tool"]
        else:
            cmd = [str(PY), "-u", str(TOOL)]
        cmd += ["--log-dir", str(LOGS)]
        if wait:
            cmd += ["--wait", str(wait)]
        cmd += args
        self.say("\n=== %s ===" % title, "me")
        self.say("> " + " ".join(('"%s"' % c) if " " in c else c for c in cmd[1:]), "me")
        self.set_status(title + " ...", ACCENT)
        self.progress.configure(value=0)
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(
            cmd, cwd=str(WORK_DIR), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.refresh()
        self.seen = set()
        threading.Thread(target=self.reader, args=(self.proc, title, on_done),
                         daemon=True).start()

    def reader(self, proc, title, on_done):
        buf = b""
        while True:
            ch = proc.stdout.read(1)
            if not ch:
                break
            if ch in (b"\n", b"\r"):
                line = buf.decode("utf-8", "replace")
                buf = b""
                if line.strip():
                    self.after(0, self.handle_line, line, ch == b"\r")
            else:
                buf += ch
        if buf.strip():
            self.after(0, self.handle_line, buf.decode("utf-8", "replace"), False)
        rc = proc.wait()
        self.after(0, self.finished, rc, title, on_done)

    def handle_line(self, line, is_progress):
        m = re.search(r"(\d{1,3})%\s*$", line)
        if m and (is_progress or len(line) < 40):
            self.progress.configure(value=int(m.group(1)))
            self.set_status(line.strip(), ACCENT)
            return
        if "Board firmware: original" in line:
            self.board_old, self.board_head = True, False
        elif "Board firmware: V16- and boot-head-capable" in line:
            self.board_old, self.board_head = False, True
        elif "Board firmware: V16-capable" in line:
            self.board_old, self.board_head = False, False
        low = line.lower()
        tag = None
        if any(w in low for w in ("error", "fail", "refus", "differ", "!!!")):
            tag = "bad"
        elif any(w in low for w in ("warn", "waiting", "switch")):
            tag = "warn"
        for key, msg in MILESTONES:
            if key in line and key not in self.seen:
                self.seen.add(key)
                tag = "good"
                self.set_status(msg, "#1a7f37")
        self.log.insert("end", line.rstrip() + "\n", tag or ())
        self.log.see("end")

    def finished(self, rc, title, on_done):
        self.proc = None
        if rc == 0:
            self.say("=== %s: OK ===" % title, "good")
            self.set_status("%s: done." % title, "#1a7f37")
            self.progress.configure(value=100)
            if on_done:
                on_done()
        else:
            self.say("=== %s: stopped (exit code %s) ===" % (title, rc), "bad")
            self.set_status("%s did not finish - read the red lines above." % title, "#a11")
            if self.needs_board_update() and title.startswith(("Dry run", "Write")):
                self.after(200, self.offer_board_update)
        self.refresh()

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.say("Stopped by you.", "warn")

    def do_prepare(self):
        if self.proc:
            return
        self.btns["prep"].state(["disabled"])
        self.set_status("Downloading the official V15 and V16 ...", ACCENT)

        def work():
            import hashlib
            import urllib.request
            err = None
            try:
                DEFAULT_V15.parent.mkdir(parents=True, exist_ok=True)
                for name, dest, url, want in (("V15", DEFAULT_V15, V15_URL, V15_SHA),
                                              ("V16", DEFAULT_V16, V16_URL, V16_SHA)):
                    ok = (dest.exists() and hashlib.sha256(
                        dest.read_bytes()).hexdigest() == want)
                    if not ok:
                        req = urllib.request.Request(url, headers={"User-Agent": "fm1-unbrick"})
                        data = urllib.request.urlopen(req, timeout=60).read()
                        h = hashlib.sha256(data).hexdigest()
                        if h != want:
                            raise RuntimeError("downloaded %s has the wrong fingerprint %s"
                                               % (name, h))
                        dest.write_bytes(data)
            except Exception as e:  # noqa: BLE001
                err = e
            self.after(0, self.prepare_step2, err)
        threading.Thread(target=work, daemon=True).start()

    def prepare_step2(self, err):
        if err:
            self.after_prepare = None
            self.say("Firmware download failed: %s" % err, "bad")
            self.set_status("Prepare failed - check the internet connection.", "#a11")
            self.refresh()
            return
        self.v15 = DEFAULT_V15
        self.v16 = DEFAULT_V16
        self.check_v15()

        then, self.after_prepare = self.after_prepare, None

        def done():
            self.say("Prepared. Pico firmware: %s" % UF2, "good")
            if then:
                self.after(200, then)
        self.run(["setup", "--jl-dir", str(JL_DIR), "--uf2", str(UF2), "--yes"],
                 "Prepare", on_done=done)

    @staticmethod
    def rp2350_drive():
        """A mounted RP2350 (Pico 2) boot drive, or None."""
        import string
        for d in string.ascii_uppercase[2:]:
            info = Path("%s:\\INFO_UF2.TXT" % d)
            try:
                if info.exists() and "RP2350" in info.read_text(errors="replace"):
                    return d + ":"
            except OSError:
                continue
        return None

    def do_flash(self):
        b = BOARDS.get(self.board_var.get(), BOARDS[DEFAULT_BOARD])
        if not messagebox.askokcancel(
                "Flash the board",
                "Board: %s\n\n%s\n\n(Board already flashed by this app before? Then "
                "just leave it plugged in: it restarts by itself, no button needed.)\n\n"
                "The FM-1 must be switched OFF for this.\n\nReady?"
                % (self.board_var.get(), b["boot"])):
            return
        d = self.rp2350_drive()
        if d:
            messagebox.showerror(
                "Pico 2 / RP2350 not supported",
                "The board on %s is an RP2350 (for example a Raspberry Pi Pico 2).\n\n"
                "The FM-1 Transporter firmware only runs on the RP2040: use a Pico, Pico W, "
                "XIAO RP2040 or RP2040-Zero." % d)
            self.say("RP2350 board found on %s: not supported, use an RP2040 board." % d,
                     "bad")
            return
        self.run(["flash-xiao", str(UF2)], "Flash the board")

    def do_info(self):
        self.say("Now switch the FM-1 ON (it can take a few tries: off, wait 3 s, on).", "warn")
        self.run(["info"], "Connect FM-1", wait=180)

    def do_rekey(self):
        self.run(["rekey"], "Re-key (back to key mode)")

    def do_dump(self):
        out = BACKUPS / time.strftime("fm1-%Y%m%d-%H%M%S")
        args = ["dump", str(out)]
        if self.v15:
            args += ["--v15", str(self.v15)]

        def done():
            self.last_dump = self.newest_dump()
            self.dry_ok = False
            self.fix_head = False
            self.say("Backup saved: %s" % self.last_dump, "good")
            kind = self.target()
            if kind == "V16":
                self.say("This FM-1 has V16 boot code: steps 5 and 6 will write the official "
                         "V16 (V15 firmware does not start on V16 boot code).", "warn")
                if self.board_old:
                    self.after(200, self.offer_board_update)
            elif kind == "V15":
                self.say("This FM-1 has V15 boot code: steps 5 and 6 write the official V15.",
                         "me")
            else:
                self.say("This FM-1's boot code is neither the stock V15 nor V16 one (for "
                         "example m-bootloader).", "warn")
                self.after(200, self.offer_head_fix)
        self.run(args, "Back up", on_done=done, wait=180)

    def restore_args(self):
        if self.target() == "V16":
            return ["restore", str(self.v16), "--ref", str(self.last_dump), "--verify-v16"]
        args = ["restore", str(self.v15), "--ref", str(self.last_dump), "--verify-v15"]
        if self.fix_head and self.foreign_head():
            args.append("--restore-head")
        return args

    def do_dry(self):
        if self.needs_board_update():
            self.offer_board_update()
            return

        def done():
            self.dry_ok = True
        self.run(self.restore_args(), "Dry run", on_done=done, wait=180)

    def do_write(self):
        kind = "V16" if self.target() == "V16" else "V15"
        where = ("0x4000-0xA8FFF" if kind == "V16" else "0x4000-0x92FFF")
        head = kind == "V15" and self.fix_head and self.foreign_head()
        txt = simpledialog.askstring(
            "Write %s" % kind,
            ("This writes the official %s firmware to the FM-1\n"
             "(%s; boot head, Bluetooth data and sounds are not touched).\n\n" % (kind, where)
             if not head else
             "This writes the official V15 firmware where it differs (%s)\n"
             "AND puts the stock V15 boot code back (0x0000-0x3FFF, written last).\n"
             "Bluetooth data and sounds are not touched.\n\n" % where) +
            "Battery charged? Wires steady?\n\nType WRITE to continue:",
            parent=self)
        if txt != "WRITE":
            self.say("Write cancelled.", "warn")
            return

        def done():
            messagebox.showinfo("Done", "%s%s is written and verified.\n\nSwitch the FM-1 "
                                "off, remove the three wires, and switch it on."
                                % (kind, " and the stock boot code" if head else ""))
        self.run(self.restore_args() + ["--write", "--yes"], "Write %s" % kind, on_done=done,
                 wait=180)


def single_instance():
    """True if this is the only FM-1 Unbrick window (two would fight over the Pico)."""
    try:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        single_instance.handle = k32.CreateMutexW(None, False, "Local\\FM1UnbrickApp")
        return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
    except Exception:  # noqa: BLE001
        return True


if __name__ == "__main__":
    if not single_instance():
        r = tk.Tk()
        r.withdraw()
        messagebox.showwarning("FM-1 Unbrick", "FM-1 Unbrick is already open.\n\n"
                               "Use that window: two copies would fight over the Pico.")
        sys.exit(0)
    App().mainloop()
