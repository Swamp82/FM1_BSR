"""FM-1 Unbrick - a one-window Windows app around MvaveFM1Unbricker's
fm1_transporter_recover.py (Raspberry Pi Pico as the FM-1 Transporter).

Each button runs one command of the tool and shows its output. Nothing is ever
written to the FM-1 except by the "Write V15" button, after a typed WRITE.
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
BACKUPS = DATA / "backups"
LOGS = DATA / "logs"
WORK_DIR = DATA
V15_SHA = "db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a"
V15_URL = "https://github.com/Quixotic7/FM1Backups/raw/HEAD/V15-FM-1.fwsc"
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
     "Downloads the official V15 firmware (from Quixotic7/FM1Backups) and JieLi's loader "
     "(from kagaimiq/jl-uboot-tool), checks their fingerprints and builds the Pico firmware. "
     "Needs internet once."),
    ("1  Flash the Pico",
     "Unplug the Pico, hold BOOTSEL, plug it into this PC (a drive RPI-RP2 appears), "
     "then click the button. Only needed once: the Pico keeps this firmware."),
    ("2  Wire it",
     "FM-1 switched OFF. Pico pin 1 (GP0) -> D+ (green), pin 2 (GP1) -> D- (white), "
     "pin 3 -> GND (black). Red 5 V wire: NOT connected, tape it off. "
     "Charge the FM-1 battery first - it runs on its own battery."),
    ("3  Connect the FM-1",
     "Click the button, THEN switch the FM-1 on. Wait for 'UBOOT READY' and chip key 980F. "
     "No answer? Switch the FM-1 off and on again while it waits."),
    ("4  Back up",
     "Reads the whole 1 MB flash twice and checks both reads match. Keep this file: it is "
     "your FM-1's own data."),
    ("5  Dry run",
     "Compares the official V15 with your backup and shows what would be written. "
     "Writes nothing."),
    ("6  Write V15",
     "Writes only the 143 firmware sectors, checks each one, then reads everything back. "
     "About a minute. Do not touch the wires or the switch."),
    ("7  Finish",
     "Switch the FM-1 off, remove the three wires, switch it on. It should boot V15. "
     "Update to V16 later the normal way, on a full battery."),
]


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
        self.last_dump = self.newest_dump()
        self.dry_ok = False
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
        tk.Label(card, text="Wiring", bg=PANEL, fg=FG,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(8, 0))
        f = max(1.0, float(self.tk.call("tk", "scaling")) / 1.3333)
        cv = tk.Canvas(card, width=int(430 * f), height=int(268 * f), bg=PANEL,
                       highlightthickness=0)
        cv.pack(padx=6, pady=6)
        self.draw_wiring(cv)
        cv.scale("all", 0, 0, f, f)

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
            ("flash", "1  Flash the Pico", "TButton", self.do_flash),
            ("info", "3  Connect FM-1", "Go.TButton", self.do_info),
            ("dump", "4  Back up", "TButton", self.do_dump),
            ("dry", "5  Dry run", "TButton", self.do_dry),
            ("write", "6  Write V15", "Danger.TButton", self.do_write),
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
        ttk.Button(info, text="Choose V15 file...", command=self.pick_v15).pack(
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

    def draw_wiring(self, cv):
        """Straight, separate wires: FM-1 USB-C contacts (left) -> Pico pins 1-3 (right).
        The Pico is drawn from the top, USB up, so pin 1 is its top-left pin."""
        F = ("Segoe UI", 9, "bold")
        f = ("Segoe UI", 8)
        # --- USB-C side (left)
        cv.create_text(70, 18, text="FM-1 USB-C cable", fill=FG, font=F)
        cv.create_rectangle(20, 34, 120, 200, fill="#2b2b2b", outline="#111", width=2)
        # --- Pico (right), USB at the top
        cv.create_rectangle(290, 30, 420, 240, fill="#2e7d4f", outline="#1d5234", width=2)
        cv.create_rectangle(333, 14, 377, 32, fill="#bfbfbf", outline="#777")
        cv.create_text(328, 22, text="USB to PC", anchor="e", fill=MUTED, font=f)
        cv.create_text(372, 200, text="Raspberry\nPi Pico\n(top view)", fill="white",
                       font=("Segoe UI", 9, "bold"), justify="center")
        for i in range(10):          # left and right pin rows
            for x in (298, 412):
                y = 52 + i * 18
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#d9c27a", outline="")
        rows = [  # (y, signal, contact, colour, outline, pin, gpio)
            (52, "D+", "A6", GREEN, GREEN, 1, "GP0"),
            (70, "D-", "A7", "#f2f2f2", "#777777", 2, "GP1"),
            (88, "GND", "", BLACK, BLACK, 3, "GND"),
        ]
        names = {GREEN: "green", "#f2f2f2": "white", BLACK: "black"}
        for y0, sig, contact, col, edge, pin, gp in rows:
            yc = 60 + (pin - 1) * 40          # wire height at the cable end
            # contact label inside the cable block
            cv.create_text(30, yc, text="%s %s" % (sig, contact), anchor="w", fill="white",
                           font=F)
            # wire: cable -> bend -> pin (a separate bend column per wire, no overlaps)
            bx = 214 + (pin - 1) * 18
            pts = (120, yc, bx, yc, bx, y0, 298, y0)
            cv.create_line(*pts, fill=edge, width=7, joinstyle="round")
            cv.create_line(*pts, fill=col, width=4, joinstyle="round")
            cv.create_text(126, yc - 11, text="%s  (%s)" % (sig, names[col]), anchor="w",
                           fill=FG, font=F)
            # pin marker + label on the board
            cv.create_oval(292, y0 - 6, 304, y0 + 6, fill="#ffd54a", outline="#a07800", width=2)
            cv.create_text(308, y0, text="pin %d  %s" % (pin, gp), anchor="w", fill="white",
                           font=("Segoe UI", 8, "bold"))
        # 5 V: not connected
        cv.create_text(30, 180, text="5V VBUS", anchor="w", fill="#ff9b9b", font=F)
        cv.create_line(120, 180, 170, 180, fill=RED, width=4)
        cv.create_rectangle(168, 172, 184, 188, fill="#e0d6a8", outline="#a59a6a")
        cv.create_text(190, 174, text="NOT connected", anchor="w", fill=RED, font=F)
        cv.create_text(190, 190, text="(tape it off)", anchor="w", fill=RED, font=f)
        cv.create_text(20, 258, text="Only this way round works: D+ -> pin 1, D- -> pin 2",
                       anchor="w", fill=FG, font=F)
    # --------------------------------------------------------------- helpers
    def newest_dump(self):
        if not BACKUPS.exists():
            return None
        bins = sorted(BACKUPS.rglob("*.bin"), key=lambda p: p.stat().st_mtime)
        bins = [b for b in bins if b.stat().st_size == 1 << 20]
        return bins[-1] if bins else None

    def refresh(self):
        self.files.configure(text="V15 file:  %s\nBackup:    %s" % (
            self.v15 or "not chosen", self.last_dump or "none yet (step 4)"))
        busy = self.proc is not None
        for k, b in self.btns.items():
            b.state(["disabled"] if busy else ["!disabled"])
        if not busy:
            if not UF2.exists():
                self.btns["flash"].state(["disabled"])
            if not self.v15:
                self.btns["dry"].state(["disabled"])
                self.btns["write"].state(["disabled"])
            if not self.last_dump:
                self.btns["dry"].state(["disabled"])
                self.btns["write"].state(["disabled"])
            if not self.dry_ok:
                self.btns["write"].state(["disabled"])
        self.stop_btn.state(["!disabled"] if busy else ["disabled"])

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
        if ok and not (UF2.exists() and self.v15):
            self.say("First time? Click '0  Prepare' (needs internet once).", "warn")
        self.say("FM-1 Unbrick ready. Python %s" % sys.version.split()[0], "me")
        self.say("Backups go to: %s" % BACKUPS, "me")
        self.check_v15()
        self.set_status("Ready. Start at step 1 if the Pico is new, otherwise step 3."
                        if ok else "Something is missing - see the log.",
                        FG if ok else "#a11")

    def check_v15(self):
        if not self.v15:
            return
        import hashlib
        h = hashlib.sha256(Path(self.v15).read_bytes()).hexdigest()
        if h == V15_SHA:
            self.say("V15 file checked: official V15 (sha256 %s...)" % h[:16], "good")
        else:
            self.say("WARNING: %s is NOT the official V15 (sha256 %s...). The tool will refuse "
                     "it; choose the right file." % (self.v15.name, h[:16]), "bad")

    def pick_v15(self):
        p = filedialog.askopenfilename(title="Choose the official V15 FM-1.fwsc",
                                       filetypes=[("FM-1 firmware", "*.fwsc"), ("All", "*.*")])
        if p:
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
        self.refresh()

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.say("Stopped by you.", "warn")

    def do_prepare(self):
        if self.proc:
            return
        self.btns["prep"].state(["disabled"])
        self.set_status("Downloading the official V15 ...", ACCENT)

        def work():
            import hashlib
            import urllib.request
            err = None
            try:
                DEFAULT_V15.parent.mkdir(parents=True, exist_ok=True)
                ok = (DEFAULT_V15.exists() and hashlib.sha256(
                    DEFAULT_V15.read_bytes()).hexdigest() == V15_SHA)
                if not ok:
                    req = urllib.request.Request(V15_URL, headers={"User-Agent": "fm1-unbrick"})
                    data = urllib.request.urlopen(req, timeout=60).read()
                    h = hashlib.sha256(data).hexdigest()
                    if h != V15_SHA:
                        raise RuntimeError("downloaded V15 has the wrong fingerprint %s" % h)
                    DEFAULT_V15.write_bytes(data)
            except Exception as e:  # noqa: BLE001
                err = e
            self.after(0, self.prepare_step2, err)
        threading.Thread(target=work, daemon=True).start()

    def prepare_step2(self, err):
        if err:
            self.say("V15 download failed: %s" % err, "bad")
            self.set_status("Prepare failed - check the internet connection.", "#a11")
            self.refresh()
            return
        self.v15 = DEFAULT_V15
        self.check_v15()

        def done():
            self.say("Prepared. Pico firmware: %s" % UF2, "good")
        self.run(["setup", "--jl-dir", str(JL_DIR), "--uf2", str(UF2), "--yes"],
                 "Prepare", on_done=done)

    def do_flash(self):
        if not messagebox.askokcancel(
                "Flash the Pico",
                "Hold BOOTSEL while plugging the Pico into this PC, so the RPI-RP2 drive "
                "appears.\n\nThe FM-1 must NOT be connected for this.\n\nReady?"):
            return
        self.run(["flash-xiao", str(UF2)], "Flash the Pico")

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
            self.say("Backup saved: %s" % self.last_dump, "good")
        self.run(args, "Back up", on_done=done, wait=180)

    def restore_args(self):
        return ["restore", str(self.v15), "--ref", str(self.last_dump), "--verify-v15"]

    def do_dry(self):
        def done():
            self.dry_ok = True
        self.run(self.restore_args(), "Dry run", on_done=done, wait=180)

    def do_write(self):
        txt = simpledialog.askstring(
            "Write V15",
            "This writes the official V15 firmware to the FM-1\n"
            "(143 sectors, 0x4000-0x92FFF; boot head and your data are not touched).\n\n"
            "Battery charged? Wires steady?\n\nType WRITE to continue:", parent=self)
        if txt != "WRITE":
            self.say("Write cancelled.", "warn")
            return

        def done():
            messagebox.showinfo("Done", "V15 is written and verified.\n\nSwitch the FM-1 off, "
                                "remove the three wires, and switch it on.")
        self.run(self.restore_args() + ["--write", "--yes"], "Write V15", on_done=done,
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
