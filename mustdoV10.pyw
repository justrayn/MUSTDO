"""
MUSTDO.EXE - an always-on-top retro checklist for Windows.

Double-click this file (needs Python from python.org, which includes tkinter).
For the system-tray icon, run once:  pip install pystray pillow
Emergency exit: tray icon -> Quit, or Ctrl+Shift+Q while the window is focused
(or end "pythonw.exe" in Task Manager).

Side quests (one-time tasks): shown under the dailies, and once all dailies are done they
float on screen. Global hotkeys (work in any app):
    Alt+H  = click-through on/off for the floating list (only its X button stays clickable)
    Alt+C  = hide / show the floating list
Distraction check: while dailies are unfinished, opening TikTok / Instagram / X / Facebook asks if you're working.
Side-quest timer ("Do it now"): while it runs, those sites show a random picture + quote from the "inspo"
folder (put pictures there; add a same-name .txt file with quotes, one per line).
The "inspo" folder must sit NEXT TO this file:  mustdoV9.pyw  +  inspo\akko.png  +  inspo\akko.txt
Side quests can be set to appear only on certain days / from a certain time (tick days in Edit mode).
Once per day (first launch of the day) a "Good morning" window shows all your inspirations.
Parking Lot tab = your idea list (YouTube / Editing / Other). Press Alt+N anywhere to save an idea fast.
Cue cards (Alt+R, or the Record button): your idea's notes one line at a time while recording.
Starting a task shows when you started + how long it's been (no countdown). The bottom-right bar can be dragged.
Fun timer + fun bank (tiny, bottom right of the side-quest box and the checklist; Alt+P): focus earns fun minutes,
fun time ends with a hard-to-ignore alarm. Daily log -> recap every 10 sessions + Sunday-morning weekly recap.
The timer hides together with the box; the arrow sits on the box's title bar.
While the box is hidden, a banner slides out of the arrow every 2 hours listing your unfinished side quests.
Alt+S adds a side quest from anywhere. The side-quest list remembers if you left it hidden.
That window is hidden from screen capture (OBS display / region capture) on Windows 10 2004+ / 11.
"""
import tkinter as tk
import json, math, os, queue, random, re, threading, time
import datetime as dt

try:
    import winsound
except ImportError:
    winsound = None

# ----------------------------- settings you can edit -----------------------------
MAX_SKIPS = 3            # "skip 15 min" uses allowed per day
SKIP_MINUTES = 15
EXTRA_MINUTES = 10       # added when you answer "Not yet" after a timer
DIM_SCREEN = True       # True = darken the whole screen behind the window
DAY_STARTS_AT_HOUR = 4   # 4 = list resets at 4:00 AM (use 0 for midnight)
CONGRATS_SECONDS = 12    # how long the "see you tomorrow" window stays before it hides
DEFAULT_TASKS = [        # (name, minutes or None for a plain checkbox)
    ("Clean the room", None),
    ("Take medicine", None),
    ("Exercise", 30),
    ("Start assignments", 45),
    ("Practice streaming", 60),
]
SIDE_TITLE = "SIDE QUESTS"      # name of the one-time task list
FLOAT_WIDTH = 380               # width of the floating side-quest window
FLOAT_LIST_MAX_H = 190          # floating list scrolls after this height (px); drag the corner grip to resize
MAIN_LIST_MAX_H = 400           # same for the main window
PILL_OPACITY = 0.3              # the little corner bar (class / snooze / working) is this see-through until you hover it
CLASS_PILL = "chip"             # "chip" = tiny draggable timer during class, "hidden" = nothing on screen (tray: End class early)
CHIP_DEFAULT_POS = (12, 36)     # where the class chip starts (top-left, under the title bars); drag it to move it
LOCK_OPACITY = 0.4              # how solid the floating list is while click-through (0.1 = ghost, 1.0 = solid)
SIDE_TIMER_CHOICES = [(10, "10 min"), (30, "30 min"), (60, "1 hr")]   # "Do it now" buttons for side quests
INSPO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspo")   # pictures (+ same-name .txt with quotes)
INSPO_MAX = (520, 360)          # biggest size a picture is shown at
DEFAULT_QUOTES = [              # used when a picture has no .txt file next to it
    "Do the work now. Be chaotic after.",
    "Future you is watching. Make them proud.",
    "You don't need more time. You need to start.",
    "One tiny step beats ten perfect plans.",
]
BOOST_LINES = [                 # the "+" button in the side-quest list shows one of these + a random inspo picture
    "You're not talented, but you're hardworking.",
    "Max out your creative side.",
]
NUDGE_ON = True                 # every NUDGE_EVERY_MIN minutes, while the box is hidden, a banner slides out of the arrow
NUDGE_EVERY_MIN = 120           # ...and tells you how many side quests are left, then shows a few of them
NUDGE_COUNT_SEC = 3.0           # how long the "N side quests left" part stays
NUDGE_ITEM_SEC = 2.5            # how long each item stays
NUDGE_MAX_ITEMS = 3             # how many items to show one by one
NUDGE_BEEP = True               # one soft beep when it appears
NUDGE_WIDTH, NUDGE_H = 300, 20  # size of the banner
ARROW_SHOWS_TIME = False        # True = while the box is hidden, the arrow tab also shows the countdown ("v 12:34")
STAR_ON_MAIN_QUESTS = True      # False = the star only exists on side quests (main quests lose their star)
IDEA_TAGS = ["YouTube", "Editing", "Other"]     # tags for the Parking Lot (rename / add your own)
IDEA_COLORS = {"YouTube": "#c00000", "Editing": "#000080", "Other": "#606060"}
POMO_SNOOZE_MIN = 5             # "5 more minutes" button when fun time ends
POMO_MAX_SNOOZES = 1            # how many times you may snooze one fun break
POMO_WARN_SEC = 60              # beep + flash when this many seconds of fun are left
POMO_REPEAT_SEC = 20            # the "fun time's over" alert beeps again this often until you answer it
POMO_KEY = "P"                  # Alt+<key> starts / pauses the timer
ASK_LABEL_ON_START = True       # a one-line "what are you doing?" box when you start a task / side quest
FUN_PER_FOCUS_MIN = 0.2         # fun bank: every 25 min of focus earns 5 min of fun
FUN_MIN_BLOCK = 5               # a fun block is at least this long (even with an empty bank)
FUN_MAX_MIN = 45                # ...and at most this long
FOCUS_CREDIT_CAP_MIN = 120      # one session can earn fun for at most this many focus minutes
RECAP_EVERY = 10                # "what did I do today" pops up after this many finished sessions
WEEK_RECAP_ON_SUNDAY = True     # ...and a recap of the week on Sunday morning
HIDE_LIST_WHILE_RECORDING = True  # opening the cue cards hides the side-quest list (and its arrow); closing them brings it back
QUICK_SIDE_KEY = "S"            # Alt+<key> adds a side quest from anywhere
CUE_KEY = "R"                   # Alt+<key> shows / hides the cue cards (Alt+PageDown next, Alt+PageUp back)
QUICK_IDEA_KEY = "N"            # Alt+<key> opens the quick-idea box from anywhere
DISTRACT_CHECK = True           # ask "are you working?" when a distracting site is open (dailies only)
DISTRACT_COOLDOWN_MIN = 3       # after "Back to work", wait this long before asking again
DISTRACT_BREAK_MIN = 10         # "Taking a break" silences the reminder this long
DISTRACTIONS = [                # (regex matched against the active window's title, name shown)
    (r"tiktok", "TikTok"),
    (r"instagram", "Instagram"),
    (r"facebook", "Facebook"),
    (r"twitter", "X (Twitter)"),
    (r"\bx\.com\b", "X (Twitter)"),
    (r"[/|]\s*x\b", "X (Twitter)"),      # tab titles look like "Home / X"
    (r"\bon x:", "X (Twitter)"),
]

GUILT_TRIPS = [
    "pls be fr",
    "just do it okay?",
    "ur getting behind pls..",
    "spam clicking won't make time go faster bestie.",
    "you have time to click this but not time to do your side quest?",
    "bro the button is literally greyed out.",
    "caught u in 4k trying to escape.",
    "the procrastination is loud today.",
    "future you is currently crying.",
    "stop clicking and look at the quote."
]
# ----------------------------------------------------------------------------------

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mustdo_state.json")
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]  # index = Python weekday()

FACE, HI, LO, DK = "#c0c0c0", "#ffffff", "#808080", "#0a0a0a"
FIELD, TEXT, MUTED = "#ffffff", "#000000", "#404040"
NAVY1, NAVY2, OK, WARN = (0, 0, 128), (16, 132, 208), "#008000", "#fff3a8"
FONT = ("Tahoma", 10)
FONT_B = ("Tahoma", 10, "bold")
FONT_BIG = ("Tahoma", 11)
TITLE_FONT = ("Courier New", 12, "bold")
TIMER_FONT = ("Courier New", 14, "bold")
ELAPSED_FONT = ("Tahoma", 10, "bold")
TRANSP = "#010101"
CONFETTI = ["#ff3b30", "#ffcc00", "#34c759", "#0a84ff", "#ff2d92", "#af52de", "#ff9500"]


# ----------------------------- state -----------------------------
def _day_now():
    return dt.datetime.now() - dt.timedelta(hours=DAY_STARTS_AT_HOUR)


def today():
    return _day_now().date().isoformat()


def yesterday():
    return (_day_now().date() - dt.timedelta(days=1)).isoformat()


def is_sched(t):
    """A side quest that only shows up on certain days and/or from a certain time."""
    return bool(t.get("days") or t.get("at"))


def parse_time(txt):
    """'14:00', '2pm', '2:30 pm', '9' -> 'HH:MM' (or None if it makes no sense)."""
    m = re.match(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m?)?\s*$", (txt or "").lower())
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap[0] == "p" else 0)
    if h > 23 or mi > 59:
        return None
    return "%02d:%02d" % (h, mi)


def sched_text(t):
    days = t.get("days")
    out = ", ".join(DAYS[i] for i in sorted(days)) if days else "every day"
    if t.get("at"):
        out += " from " + t["at"]
    return out


def fresh():
    return {
        "tasks": [{"id": "t%d" % i, "text": n, "mins": m, "done": False, "endAt": None, "star": False}
                  for i, (n, m) in enumerate(DEFAULT_TASKS)],
        "classUntil": None, "skipUntil": None, "skipsUsed": 0, "schedOff": 0,
        "date": today(), "streak": 0, "best": 0, "lastComplete": None, "schedule": [],
        "side": [],
        "chipPos": None,
        "morning": None,
        "ideas": [],
        "cue": {},
        "floatHidden": False,
        "pomo": {"phase": "fun", "running": False, "end": 0, "left": 0, "count": 0, "snoozes": 0,
                 "hidden": False, "bank": 0.0, "fun_started": 0},
        "log": [],
        "recapN": 0,
        "weekRecap": None,
        "pillPos": None,
    }


def load():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            s = json.load(f)
    except Exception:
        s = None
    if not s or "tasks" not in s:
        s = fresh()
    for k, v in fresh().items():
        s.setdefault(k, v)
    cutoff = time.time() - 21 * 86400
    s["log"] = [e for e in s["log"] if e.get("e", 0) >= cutoff]
    if s["date"] != today():  # new day: everything unchecked
        for t in s["tasks"]:
            t["done"], t["endAt"], t["startedAt"] = False, None, None
        s["classUntil"] = s["skipUntil"] = None
        s["skipsUsed"], s["schedOff"], s["date"] = 0, 0, today()
        s["pomo"]["count"] = 0   # focus blocks done today
        for t in s["side"]:      # scheduled side quests come back fresh each day
            if is_sched(t):
                t["done"], t["endAt"], t["startedAt"] = False, None, None
    return s


def save(s):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1)
    except Exception:
        pass


def fmt(sec):
    sec = max(0, int(sec))
    h, m, x = sec // 3600, sec % 3600 // 60, sec % 60
    return "%d:%02d:%02d" % (h, m, x) if h else "%d:%02d" % (m, x)


def clock(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%I:%M %p").lstrip("0")


def fmt_elapsed(sec):
    m = int(max(0, sec) // 60)
    return "%d min" % m if m < 60 else "%d h %02d min" % (m // 60, m % 60)


def day_of(ts):
    """The 'day' a timestamp belongs to (days start at DAY_STARTS_AT_HOUR, like the checklist)."""
    return (dt.datetime.fromtimestamp(ts) - dt.timedelta(hours=DAY_STARTS_AT_HOUR)).date()


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


# ----------------------------- app -----------------------------
class RetroScrollbar(tk.Canvas):
    """Windows-95 style scrollbar: dithered trough, raised arrow buttons, raised thumb."""
    BTN = 17

    def __init__(self, parent, command):
        super().__init__(parent, width=17, height=1, highlightthickness=0, bd=0, bg=FACE)
        self.command = command
        self.lo, self.hi = 0.0, 1.0
        self.drag = None
        self.rep = None
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.motion)
        self.bind("<ButtonRelease-1>", self.release)

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self.draw()

    def _raised(self, x0, y0, x1, y1):
        self.create_rectangle(x0, y0, x1, y1, fill=FACE, outline=DK)
        self.create_line(x0 + 1, y1 - 1, x0 + 1, y0 + 1, x1 - 1, y0 + 1, fill=HI)
        self.create_line(x0 + 1, y1 - 1, x1 - 1, y1 - 1, x1 - 1, y0 + 1, fill=LO)

    def _thumb(self):
        h, b = self.winfo_height(), self.BTN
        span = max(h - 2 * b, 1)
        top = b + int(self.lo * span)
        bot = max(b + int(self.hi * span), top + 14)
        if bot > h - b:
            bot = h - b
            top = max(b, bot - 14)
        return top, bot

    def draw(self):
        self.delete("all")
        w, h, b = self.winfo_width(), self.winfo_height(), self.BTN
        if w < 4 or h < 2 * b:
            return
        self.create_rectangle(0, 0, w, h, fill=FACE, outline="")
        self.create_rectangle(0, b, w, h - b, fill=HI, outline="", stipple="gray50")
        self._raised(0, 0, w - 1, b - 1)
        self._raised(0, h - b, w - 1, h - 1)
        cx = w // 2
        self.create_polygon(cx - 4, b // 2 + 2, cx + 4, b // 2 + 2, cx, b // 2 - 3, fill=DK, outline="")
        y0 = h - b // 2 - 3
        self.create_polygon(cx - 4, y0, cx + 4, y0, cx, y0 + 5, fill=DK, outline="")
        if self.hi - self.lo < 0.999:
            top, bot = self._thumb()
            self._raised(0, top, w - 1, bot)

    def _auto(self, args, first):
        self.command(*args)
        self.rep = self.after(350 if first else 60, lambda: self._auto(args, False))

    def press(self, e):
        self.release(None)
        h, b = self.winfo_height(), self.BTN
        if e.y < b:
            self._auto(("scroll", -1, "units"), True)
        elif e.y > h - b:
            self._auto(("scroll", 1, "units"), True)
        elif self.hi - self.lo < 0.999:
            top, bot = self._thumb()
            if top <= e.y <= bot:
                self.drag = e.y - top
            else:
                self.command("scroll", -1 if e.y < top else 1, "pages")

    def motion(self, e):
        if self.drag is None:
            return
        span = max(self.winfo_height() - 2 * self.BTN, 1)
        frac = (e.y - self.drag - self.BTN) / span
        self.command("moveto", max(0.0, min(1.0 - (self.hi - self.lo), frac)))

    def release(self, _e):
        self.drag = None
        if self.rep:
            try:
                self.after_cancel(self.rep)
            except Exception:
                pass
            self.rep = None


class ScrollArea(tk.Frame):
    """A frame whose contents (self.inner) scroll vertically with a retro scrollbar."""

    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg, bd=0, highlightthickness=0)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, height=1, yscrollincrement=24)
        self.bar = RetroScrollbar(self, self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._id = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=(0, 0, e.width, e.height)))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._id, width=e.width))

    def wheel(self, delta):
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-2 if delta > 0 else 2, "units")

    def pos(self):
        try:
            return self.canvas.yview()[0]
        except tk.TclError:
            return 0.0

    def restore(self, frac):
        self.update_idletasks()
        self.canvas.yview_moveto(frac)


class ResizeGrip(tk.Canvas):
    """Little diagonal grip in a window corner; drag to resize."""

    def __init__(self, parent, getsize, setsize, bg=FACE):
        super().__init__(parent, width=16, height=16, highlightthickness=0, bd=0, bg=bg)
        for cur in ("size_nw_se", "bottom_right_corner", "sizing"):   # name differs per OS
            try:
                self.configure(cursor=cur)
                break
            except tk.TclError:
                continue
        for k in (4, 8, 12):
            self.create_line(15, k + 1, k + 1, 15, fill=HI)
            self.create_line(15, k, k, 15, fill=LO)
        self.getsize, self.setsize = getsize, setsize
        self.start = None
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.move)

    def press(self, e):
        w, h = self.getsize()
        self.start = (e.x_root, e.y_root, w, h)

    def move(self, e):
        if self.start:
            x, y, w, h = self.start
            self.setsize(w + e.x_root - x, h + e.y_root - y)


class App:
    def __init__(self):
        try:  # sharp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        self.s = load()
        self.root = tk.Tk()
        self.root.withdraw()
        self.hide_from_taskbar(self.root)
        self.root.bind_all("<MouseWheel>", self.on_wheel)
        self.alerted = set()
        self.last_key = ""
        self.editing = False
        self.view = "main"
        self.show_class_panel = False
        self.peek = False
        self.manual_open = False      # opened on purpose from the tray icon
        self.auto_close_edit = False
        self.congrats_until = 0
        self.confetti_pending = False
        self.confetti_running = False
        self.confetti_win = None
        self.congrats_canvas = None
        self.cur_mode = "overlay"
        self.was_done = False
        self.idle_seconds = 0
        self.cmds = queue.Queue()     # commands coming from the tray thread
        self.tray = None
        self.dyn = []  # (label, function returning text) refreshed every second
        self.float_hidden = bool(self.s.get("floatHidden", False))   # Alt+C / X button / the arrow (remembered)
        self.cue_hid_float = False    # True while the cue cards are hiding the list for you
        self.qs_win = None            # Alt+S quick side-quest popup
        self.qs_entry = None
        self.qs_hint = None
        self.float_locked = False     # Alt+H (click-through)
        self.float_xy = None          # where the floating list was dragged to
        self.float_w = FLOAT_WIDTH
        self.nag = None
        self.nag_open = False
        self.nag_quiet_until = 0
        self.nag_kind = "work"
        self.nag_anim = None
        self.nag_imgs = []
        self.nag_lbl = None
        self.nag_fn = None
        self.side_pick = None         # side quest whose timer-length picker is open
        self.float_dyn = []
        self.float_size = None        # set when you drag the floating list's corner grip
        self.float_collapsed = False
        self.float_area = None
        self.main_size = None         # same for the main window
        self.main_pos = None
        self.main_collapsed = False
        self.main_area = None
        self.class_pop = None
        self.class_lbl = self.class_fn = None
        self.timeups = {}             # side-quest id -> (window, task): open "time's up" popups
        self.morning_win = None       # the daily "Good morning" window
        self.idea_tag_var = tk.StringVar(master=self.root, value=IDEA_TAGS[0])
        self.idea_filter_var = tk.StringVar(master=self.root, value="All")
        self.idea_open = None         # id of the idea whose details panel is open
        self.idea_win = None          # the Alt+N quick-idea popup
        self.idea_entry = None
        self.new_idea = None
        self.boost_open = False       # the "+" panel in the side-quest list
        self.boost_anim = False
        self.boost_text = ""
        self.boost_img = None
        self.cue_win = None           # cue cards window (for recording)
        self.cue_idea_id = None
        self.cue_i = 0
        self.morning_imgs = []
        self.side_seen = {t["id"] for t in self.side_visible_list()}

        self.dim = self.make_window()
        self.dim.configure(bg="black")
        self.dim.attributes("-alpha", 0.45)
        self.dim.geometry("%dx%d+0+0" % (self.root.winfo_screenwidth(), self.root.winfo_screenheight()))
        self.dim.withdraw()
        self.win = self.make_window()
        self.win.withdraw()
        self.pill = self.make_window()
        self.pill.withdraw()
        self.float = self.make_window()
        self.float.withdraw()
        self.xwin = self.make_window()   # tiny separate X button so it stays clickable when the list is click-through
        self.xwin.withdraw()
        xl = tk.Label(self.xwin, text="x", font=("Tahoma", 9, "bold"), bg=FACE, fg=DK, relief="raised", bd=2,
                      cursor="hand2")
        xl.pack(fill="both", expand=True)
        xl.bind("<Button-1>", lambda e: self.hide_float())
        self.shade_anim = False
        self.shade = self.make_window()   # tiny arrow at the top of the screen: one click hides / shows the list
        self.shade.withdraw()
        self.shade_lbl = tk.Label(self.shade, text="\u25b2", font=("Tahoma", 9, "bold"), bg=FACE, fg=DK,
                                  relief="raised", bd=2, cursor="hand2")
        self.shade_lbl.pack(fill="both", expand=True)
        self.shade_lbl.bind("<Button-1>", self.shade_click)
        self.pomo_alert = None
        self.pomo_alert_kind = None
        self.pomo_alert_hd = None
        self.pomo_img = None
        self.pomo_warned = False
        self.pomo_quiet_val = None
        self.label_win = None
        self.label_cb = None
        self.label_entry = None
        self.recap_win = None
        self.recap_pending = None
        self.popup_quiet_until = 0
        self.nudge = None
        self.nudge_win = None
        self.nudge_after = None
        self.nudge_was_hidden = False
        self.nudge_next = time.time() + NUDGE_EVERY_MIN * 60
        self.pomo_win = None
        self.pomo_minis = {}          # the tiny timers built into the side-quest box / main window
        self.shade_w = 44

        try:
            os.makedirs(INSPO_DIR, exist_ok=True)     # so you can see where the pictures go
        except OSError:
            pass
        self.check_complete()
        self.congrats_until, self.confetti_pending = 0, False  # no party for work finished earlier
        self.was_done = self.all_done()
        save(self.s)
        self.tray_ok = self.start_tray()
        self.start_hotkeys()
        self.render()
        self.root.after(1000, self.tick)
        self.root.after(200, self.poll)

    # ---- windows ----
    def make_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)          # no native title bar -> can't be closed/minimised
        w.attributes("-topmost", True)
        w.configure(bg=FACE)
        w.protocol("WM_DELETE_WINDOW", lambda: None)
        w.bind("<Alt-F4>", lambda e: "break")
        w.bind("<Control-Shift-Q>", self.quit_app)
        w.bind("<Control-Shift-q>", self.quit_app)
        w.bind("<Control-Shift-C>", lambda e: self.handle("preview"))
        w.bind("<Control-Shift-c>", lambda e: self.handle("preview"))
        w.withdraw()
        self.hide_from_taskbar(w)
        w.deiconify()
        return w

    def hide_from_taskbar(self, w):
        """Keep the window out of the taskbar and Alt+Tab (Windows 'tool window' style)."""
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.windll.user32
            u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
            w.update_idletasks()
            i = w.winfo_id()
            for h in {u.GetParent(i) or i, i}:
                st = u.GetWindowLongW(h, -20)                       # GWL_EXSTYLE
                st = (st | 0x80) & ~0x40000                         # TOOLWINDOW on, APPWINDOW off
                u.SetWindowLongW(h, -20, st)
        except Exception:
            pass

    def quit_app(self, _e=None):
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        self.root.destroy()

    def btn(self, parent, text, cmd, bold=False, disabled=False):
        return tk.Button(parent, text=text, command=cmd, font=FONT_B if bold else FONT, bg=FACE,
                         activebackground=FACE, disabledforeground=LO, relief="raised", bd=2,
                         padx=8, pady=1, state="disabled" if disabled else "normal",
                         cursor="arrow" if disabled else "hand2")

    BULB = [
        "....KKKKK....",
        "...KYYYYYK...",
        "..KYWWYYYYK..",
        ".KYWYYYYYYYK.",
        ".KYWYYYYYYYK.",
        ".KYYYYYYYYYK.",
        ".KYYYYYYYYYK.",
        "..KYYYYYYYK..",
        "...KYYYYYK...",
        "....KYYYK....",
        "....KGGGK....",
        "....KKKKK....",
        "....KGGGK....",
        ".....KKK.....",
    ]

    def bulb_icon(self):
        """13x14 pixel-art lightbulb drawn with plain Tk (no Pillow needed)."""
        if getattr(self, "_bulb", None) is None:
            cols = {"K": DK, "Y": "#ffe000", "W": "#ffffff", "G": LO}
            img = tk.PhotoImage(master=self.root, width=13, height=len(self.BULB))
            for y, row in enumerate(self.BULB):
                for x, ch in enumerate(row):
                    if ch in cols:
                        img.put(cols[ch], (x, y))
            self._bulb = img
        return self._bulb

    def inspo_button(self, parent):
        """Win95-style grey button with a pixel lightbulb: matches the rest of the UI."""
        return tk.Button(parent, image=self.bulb_icon(),
                         command=lambda: self.show_nag("Manual", "manual"),
                         font=FONT_B, bg=FACE, activebackground=FACE, relief="raised", bd=2,
                         padx=8, pady=2, cursor="hand2")

    def entry(self, parent, width=12):
        e = tk.Entry(parent, width=width, font=FONT, bg=FIELD, fg=TEXT, relief="sunken", bd=2,
                     insertbackground=TEXT)
        e.bind("<Button-1>", lambda ev: ev.widget.focus_force())
        return e

    def on_wheel(self, e):
        try:
            w = self.root.winfo_containing(e.x_root, e.y_root)
        except Exception:
            return
        while w is not None:
            if isinstance(w, ScrollArea):
                w.wheel(e.delta)
                return
            w = getattr(w, "master", None)

    def title_bar(self, parent, text, main=False, draggable_window=None):
        c = tk.Canvas(parent, height=24, highlightthickness=0, bd=0, bg="#000080")
        c.pack(fill="x", padx=2, pady=2)

        if draggable_window:
            c.configure(cursor="fleur")
            drag = {}
            def start(e):
                drag["x"] = e.x_root - draggable_window.winfo_x()
                drag["y"] = e.y_root - draggable_window.winfo_y()
            def move(e):
                if "x" in drag:
                    draggable_window.geometry("+%d+%d" % (e.x_root - drag["x"], e.y_root - drag["y"]))
            c.bind("<ButtonPress-1>", start)
            c.bind("<B1-Motion>", move)

        def paint(e):
            c.delete("all")
            w = max(e.width, 2)
            for i in range(0, w, 3):
                r = i / (w - 1)
                col = "#%02x%02x%02x" % tuple(int(NAVY1[k] + (NAVY2[k] - NAVY1[k]) * r) for k in range(3))
                c.create_rectangle(i, 0, i + 3, 24, fill=col, outline=col)
            c.create_text(8, 12, text=text, anchor="w", fill="white", font=TITLE_FONT)
            if main:
                for k, ch in enumerate("_\u25a1x"):
                    x = w - 60 + k * 19
                    c.create_rectangle(x, 4, x + 17, 20, fill=FACE, outline=DK)
                    c.create_text(x + 9, 12, text=ch, fill=LO, font=("Tahoma", 9, "bold"))
        c.bind("<Configure>", paint)

        def click(e):
            if not main: return
            w = c.winfo_width()
            if not 4 <= e.y <= 20:
                return
            if w - 60 <= e.x <= w - 43:
                self.minimize()
            elif w - 41 <= e.x <= w - 24:
                self.root.after(10, self.toggle_main_collapse)
        if main:
            c.bind("<Button-1>", click)

    def toggle_main_collapse(self):
        self.main_collapsed = not self.main_collapsed
        self.render()

    def minimize(self):
        """"_" button: send the window away. Possible only once the dailies are done."""
        if not self.all_done():
            return
        if self.cur_mode == "congrats":
            self.dismiss_congrats()
        else:
            self.close_manual()

    # ---- logic ----
    def active_tasks(self):
        wd = _day_now().weekday()
        return [t for t in self.s["tasks"] if wd in t.get("days", [0,1,2,3,4,5,6])]

    def all_done(self):
        t = self.active_tasks()
        return len(t) > 0 and all(x["done"] for x in t)

    def overdue(self):
        n = time.time()
        return [t for t in self.active_tasks() if t["endAt"] and not t["done"] and t["endAt"] <= n]

    def running(self):
        n = time.time()
        return sorted([t for t in self.active_tasks() if t["endAt"] and not t["done"] and t["endAt"] > n],
                      key=lambda t: t["endAt"])

    def cur_streak(self):
        s = self.s
        return s["streak"] if s["lastComplete"] in (today(), yesterday()) else 0

    def check_complete(self):
        s = self.s
        if self.all_done() and s["lastComplete"] != today():
            s["streak"] = s["streak"] + 1 if s["lastComplete"] == yesterday() else 1
            s["lastComplete"] = today()
            s["best"] = max(s["best"], s["streak"])

    def celebrate(self):
        self.congrats_until = time.time() + CONGRATS_SECONDS
        self.confetti_pending = True

    def class_info(self):
        s, now = self.s, time.time()
        if s["classUntil"] and s["classUntil"] > now:
            return {"until": s["classUntil"], "name": "Class", "manual": True}
        if now < s["schedOff"]:
            return None
        d = dt.datetime.now()
        mins = d.hour * 60 + d.minute
        for e in s["schedule"]:
            if d.weekday() in e["days"]:
                a, b = to_min(e["start"]), to_min(e["end"])
                if a <= mins < b:
                    until = d.replace(hour=b // 60, minute=b % 60, second=0, microsecond=0).timestamp()
                    return {"until": until, "name": e.get("name") or "Class"}
        return None

    def mode(self):
        nat = self.natural_mode()
        return "overlay" if (self.manual_open and nat != "overlay") else nat

    def natural_mode(self):
        now = time.time()
        if self.class_info():
            return "class"
        if self.s["skipUntil"] and self.s["skipUntil"] > now:
            return "skip"
        if self.congrats_until > now:
            return "congrats"
        if self.all_done() and not self.editing and self.view == "main":
            return "done"
        if (not self.overdue() and self.running() and not self.peek
                and not self.editing and self.view == "main"):
            return "working"
        return "overlay"

    def mode_key(self):
        now = time.time()
        side_over = sum(1 for t in self.s["side"] if t.get("endAt") and not t["done"] and t["endAt"] <= now)
        return "%s:%d:%d:%d" % (self.mode(), len(self.overdue()), side_over, len(self.side_visible_list()))

    def notify(self):
        try:
            if winsound:
                if os.path.exists("alarm.wav"):
                    winsound.PlaySound("alarm.wav", winsound.SND_FILENAME | winsound.SND_ASYNC)
                else:
                    winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
            else:
                self.root.bell()
        except Exception:
            pass

    # ---- rendering ----
    def render(self):
        s, now = self.s, time.time()
        if s["classUntil"] and s["classUntil"] <= now:
            s["classUntil"] = None
        if s["skipUntil"] and s["skipUntil"] <= now:
            s["skipUntil"] = None
        if self.manual_open and self.natural_mode() == "overlay" and self.view != "ideas":
            self.manual_open = self.auto_close_edit = False
        self.last_key = self.mode_key()
        m = self.mode()
        self.cur_mode = m
        self.dyn = []
        if m != "congrats":
            self.stop_confetti()
        if m in ("overlay", "congrats"):
            self.pill.withdraw()
            self.show_win()
            if m == "congrats" and self.confetti_pending:
                self.confetti_pending = False
                self.start_confetti(self.congrats_canvas)
        elif (m == "done" or (m == "class" and CLASS_PILL == "hidden")) and self.tray_ok:
            # finished for today: nothing on screen at all (use the tray icon to reopen)
            self.win.withdraw()
            self.dim.withdraw()
            self.pill.withdraw()
        else:
            self.win.withdraw()
            self.dim.withdraw()
            self.show_pill(m)
        self.update_float()
        self.update_tray()

    def place_main(self, w, area):
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        if self.main_size and area is not None:
            ww, hh = self.main_size
        else:
            if area is not None:
                need = area.inner.winfo_reqheight()
                area.canvas.config(height=max(70, min(need, MAIN_LIST_MAX_H, sh - 220)))
                w.update_idletasks()
            ww = self.main_size[0] if self.main_size else 470
            hh = min(w.winfo_reqheight(), sh - 80)
        if self.main_pos:
            x, y = self.main_pos
        else:
            x, y = (sw - ww) // 2, max(10, (sh - hh) // 2 - 20)
        w.geometry("%dx%d+%d+%d" % (ww, hh, x, y))

    def main_getsize(self):
        return self.win.winfo_width(), self.win.winfo_height()

    def main_setsize(self, nw, nh):
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        nw, nh = max(380, min(nw, sw - 20)), max(260, min(nh, sh - 40))
        self.main_size = (nw, nh)
        self.main_pos = (self.win.winfo_x(), self.win.winfo_y())
        self.win.geometry("%dx%d+%d+%d" % (nw, nh, self.main_pos[0], self.main_pos[1]))

    def show_win(self):
        w = self.win
        frac = self.main_area.pos() if self.main_area is not None else 0.0
        for c in w.winfo_children():
            c.destroy()
        self.main_area = None
        s = self.s
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Daily Checklist", main=True)
        collapsed = self.main_collapsed and self.cur_mode != "congrats"
        if not collapsed and self.cur_mode != "congrats" and self.view in ("main", "ideas"):
            self.build_tabs(outer)
        area = None
        if collapsed:
            body = tk.Frame(outer, bg=FACE)
            body.pack(fill="x", padx=10, pady=8)
            left = [t["text"] for t in self.active_tasks() if not t["done"]]
            nxt = ("Next: " + left[0]) if left else "Everything is done!"
            tk.Label(body, text="%s   (click [] on the title bar to expand)" % nxt, font=FONT, bg=FACE,
                     anchor="w", wraplength=400, justify="left").pack(fill="x")
        else:
            area = ScrollArea(outer, FACE)
            area.pack(fill="both", expand=True, padx=4, pady=(4, 0))
            body = tk.Frame(area.inner, bg=FACE)
            body.pack(fill="both", expand=True, padx=10, pady=8)
            if self.cur_mode == "congrats":
                self.build_congrats(body)
            elif self.view == "schedule":
                self.build_sched(body)
            elif self.view == "ideas":
                self.build_ideas(body)
            else:
                self.build_main(body)
        self.main_area = area
        # status bar
        bar = tk.Frame(outer, bg=FACE)
        bar.pack(fill="x", padx=3, pady=(0, 3))
        act = self.active_tasks()
        done = sum(1 for t in act if t["done"])
        for txt in ("%d/%d done" % (done, len(act)),
                    "Streak: %d day(s)" % self.cur_streak(),
                    "Skips left: %d" % (MAX_SKIPS - s["skipsUsed"])):
            tk.Label(bar, text=txt, font=("Tahoma", 9), bg=FACE, relief="sunken", bd=1,
                     anchor="w", padx=6).pack(side="left", fill="x", expand=True, padx=1)
        if not collapsed:
            ResizeGrip(bar, self.main_getsize, self.main_setsize).pack(side="right", padx=(2, 0))
        self.place_main(w, area)
        if area is not None:
            area.restore(frac)
        if DIM_SCREEN and not self.manual_open:
            self.dim.deiconify()
            self.dim.lift()
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def toggle_star(self, t):
        was_starred = t.get("star", False)
        for x in self.s["tasks"]:
            x["star"] = False
        t["star"] = not was_starred
        if t["star"]:
            self.s["tasks"].remove(t)
            self.s["tasks"].insert(0, t)
        self.changed()

    def move_task(self, t, direction):
        idx = self.s["tasks"].index(t)
        new_idx = idx + direction
        if 0 <= new_idx < len(self.s["tasks"]):
            self.s["tasks"].pop(idx)
            self.s["tasks"].insert(new_idx, t)
            self.changed()

    def build_main(self, body):
        s, now = self.s, time.time()
        act = self.active_tasks()
        done = sum(1 for t in act if t["done"])
        total = max(len(act), 1)

        lead = tk.Frame(body, bg=FACE)
        lead.pack(fill="x")
        tk.Label(lead, text="!", font=("Tahoma", 20, "bold"), fg="#c00000", bg=FACE).pack(side="left", padx=(0, 10))
        headline = ("Everything is done for today. Nice work!" if self.all_done()
                    else "Finish everything on this list to close this window.")
        tk.Label(lead, text="%s\nBest streak: %d day(s)" % (headline, s["best"]),
                 font=FONT, bg=FACE, justify="left", anchor="w").pack(side="left")

        prog = tk.Canvas(body, height=20, bg=FIELD, relief="sunken", bd=2, highlightthickness=0)
        prog.pack(fill="x", pady=8)
        prog.update_idletasks()
        blocks = int(done / total * 30)
        for i in range(blocks):
            prog.create_rectangle(3 + i * 14, 3, 3 + i * 14 + 11, 17, fill="#000080", outline="#000080")

        lst = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
        lst.pack(fill="x")
        
        has_star = STAR_ON_MAIN_QUESTS and any(t.get("star") for t in act) and not self.editing
        
        show_tasks = s["tasks"] if self.editing else act
        for t in show_tasks:
            if has_star and not t.get("star"):
                continue
            self.build_task(lst, t, now)
            
        if has_star and len(act) > 1:
            tk.Label(lst, text="+ %d other task(s) hidden for focus (unstar to show all)" % (len(act) - 1),
                     font=("Tahoma", 8), bg=FIELD, fg=MUTED).pack(pady=4)

        if self.editing:
            row = tk.Frame(body, bg=FACE)
            row.pack(fill="x", pady=(8, 0))
            self.new_text = self.entry(row, 22)
            self.new_text.pack(side="left", padx=(0, 4))
            self.new_mins = self.entry(row, 6)
            self.new_mins.pack(side="left")
            tk.Label(row, text="min (optional)", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=4)
            self.btn(row, "Add task", self.add_task, bold=True).pack(side="left", padx=(6, 0))
            
            day_row = tk.Frame(body, bg=FACE)
            day_row.pack(fill="x", pady=(2, 8))
            tk.Label(day_row, text="Days:", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
            self.task_day_vars = []
            for d in DAYS:
                v = tk.IntVar(value=1)
                self.task_day_vars.append(v)
                tk.Checkbutton(day_row, text=d, variable=v, font=("Tahoma", 8), bg=FACE, activebackground=FACE).pack(side="left")
                
            self.build_side_section(body)
            r2 = tk.Frame(body, bg=FACE)
            r2.pack(fill="x", pady=(10, 0))
            self.btn(r2, "Done editing", self.toggle_edit, bold=True).pack(side="left")
            return

        if not has_star:
            self.build_side_section(body)

        foot = tk.Frame(body, bg=FACE)
        foot.pack(fill="x", pady=(10, 0))
        left = MAX_SKIPS - s["skipsUsed"]
        self.btn(foot, "I'm in class", self.toggle_class_panel).pack(side="left", padx=(0, 6))
        self.btn(foot, "Skip %d min (%d left)" % (SKIP_MINUTES, left), self.skip, disabled=left <= 0).pack(side="left", padx=(0, 6))
        foot2 = tk.Frame(body, bg=FACE)
        foot2.pack(fill="x", pady=(6, 0))
        self.btn(foot2, "Schedule", self.open_sched).pack(side="left", padx=(0, 6))
        self.btn(foot2, "Edit", self.toggle_edit).pack(side="left", padx=(0, 6))
        self.inspo_button(foot2).pack(side="left", padx=(0, 6))
        if self.running() and not self.manual_open:
            self.btn(foot2, "Back to work", self.hide_peek, bold=True).pack(side="left")
        if self.manual_open:
            self.btn(foot2, "Close", self.close_manual, bold=True).pack(side="left")
        self.build_pomo_mini(foot2, "main")

        if self.show_class_panel:
            g = tk.LabelFrame(body, text=" How long is your class? ", font=FONT, bg=FACE, padx=8, pady=6)
            g.pack(fill="x", pady=(10, 0))
            r = tk.Frame(g, bg=FACE)
            r.pack(fill="x")
            for h in (1, 1.5, 2, 3):
                self.btn(r, "%g hr" % h, lambda h=h: self.start_class(h)).pack(side="left", padx=(0, 6))
            r3 = tk.Frame(g, bg=FACE)
            r3.pack(fill="x", pady=(6, 0))
            self.class_hours = self.entry(r3, 6)
            self.class_hours.pack(side="left")
            tk.Label(r3, text="hours", font=FONT, bg=FACE).pack(side="left", padx=4)
            self.btn(r3, "Hide window", self.start_custom_class, bold=True).pack(side="left", padx=6)

    def build_task(self, lst, t, now):
        is_starred = STAR_ON_MAIN_QUESTS and t.get("star", False)
        row_bg = "#fffae6" if (is_starred and not t["done"]) else FIELD
        
        row = tk.Frame(lst, bg=row_bg)
        row.pack(fill="x", padx=2, pady=2)
        top = tk.Frame(row, bg=row_bg)
        top.pack(fill="x")
        
        if STAR_ON_MAIN_QUESTS:
            star_lbl = tk.Label(top, text="\u2605" if is_starred else "\u2606", font=FONT_B,
                                fg="#ff9900" if is_starred else MUTED, bg=row_bg, cursor="hand2")
            star_lbl.bind("<Button-1>", lambda e, t=t: self.toggle_star(t))
            star_lbl.pack(side="left", padx=(4, 2), pady=2)

        box = tk.Label(top, text="\u2713" if t["done"] else " ", width=2, font=FONT_B, fg=OK, bg=row_bg,
                       relief="sunken", bd=2, cursor="hand2")
        box.bind("<Button-1>", lambda e, t=t: self.toggle(t))
        box.pack(side="left", padx=(2, 8), pady=2)
        
        days_str = ""
        tdays = t.get("days", [0,1,2,3,4,5,6])
        if len(tdays) < 7:
            days_str = " [" + ",".join(DAYS[d] for d in tdays) + "]"
        label = t["text"] + days_str + ("   (%d min)" % t["mins"] if t["mins"] else "")
        tk.Label(top, text=label, font=("Tahoma", 11, "overstrike") if t["done"] else FONT_BIG,
                 fg=MUTED if t["done"] else TEXT, bg=row_bg, anchor="w").pack(side="left", fill="x", expand=True)
                 
        if self.editing:
            idx = self.s["tasks"].index(t)
            self.btn(top, "Del", lambda t=t: self.delete(t)).pack(side="right", padx=2)
            self.btn(top, "\u25bc", lambda t=t: self.move_task(t, 1), disabled=(idx == len(self.s["tasks"])-1)).pack(side="right", padx=2)
            self.btn(top, "\u25b2", lambda t=t: self.move_task(t, -1), disabled=(idx == 0)).pack(side="right", padx=2)
            
        if t["mins"] and not t["done"] and not self.editing:
            sub = tk.Frame(row, bg=row_bg)
            sub.pack(fill="x", padx=(48, 2), pady=(4, 2))
            if t["endAt"] and t["endAt"] <= now:
                box2 = tk.Frame(sub, bg=WARN, bd=1, relief="sunken")
                box2.pack(fill="x")
                tk.Label(box2, text="Time's up! Are you done with \"%s\"?" % t["text"], font=FONT, bg=WARN,
                         anchor="w", wraplength=360, justify="left").pack(fill="x", padx=6, pady=(4, 2))
                br = tk.Frame(box2, bg=WARN)
                br.pack(fill="x", padx=6, pady=(0, 6))
                self.btn(br, "Yes, done", lambda t=t: self.mark_done(t), bold=True).pack(side="left", padx=(0, 6))
                self.btn(br, "Not yet (+%d min)" % EXTRA_MINUTES, lambda t=t: self.more_time(t)).pack(side="left")
            elif t["endAt"]:
                lb = tk.Label(sub, font=ELAPSED_FONT, bg=row_bg, fg="#000080", justify="left", anchor="w")
                lb.pack(side="left")
                self.dyn.append((lb, lambda t=t: self.elapsed_text(t)))
                lb.config(text=self.elapsed_text(t))
                self.btn(sub, "Cancel", lambda t=t: self.stop_timer(t)).pack(side="left", padx=8)
            else:
                self.btn(sub, "Start %d min timer" % t["mins"], lambda t=t: self.start_timer(t)).pack(side="left")
                tk.Label(sub, text="(hides window)", font=("Tahoma", 8), fg=MUTED, bg=row_bg).pack(side="left", padx=6)
        tk.Frame(lst, bg=LO, height=1).pack(fill="x")

    # ---- side quests (one-time tasks) ----
    def side_visible(self, t):
        """Scheduled side quests stay hidden until their day / time."""
        days = t.get("days")
        if days and _day_now().weekday() not in days:
            return False
        at = t.get("at")
        if at:
            d = dt.datetime.now()
            mins = d.hour * 60 + d.minute + (24 * 60 if d.hour < DAY_STARTS_AT_HOUR else 0)
            if mins < to_min(at):
                return False
        return True

    def side_visible_list(self):
        return [t for t in self.s["side"] if self.side_visible(t)]

    def side_pending(self):
        return [t for t in self.side_visible_list() if not t["done"]]

    def side_running(self):
        n = time.time()
        return sorted([t for t in self.s["side"] if t.get("endAt") and not t["done"] and t["endAt"] > n],
                      key=lambda t: t["endAt"])

    def build_side_row(self, lst, t, editing, controls=True, dyn=None):
        dyn = self.dyn if dyn is None else dyn
        now = time.time()
        starred = bool(t.get("star")) and not t["done"]
        bg = "#fffae6" if starred else FIELD
        row = tk.Frame(lst, bg=bg)
        row.pack(fill="x", padx=2, pady=2)
        top = tk.Frame(row, bg=bg)
        top.pack(fill="x")
        star = tk.Label(top, text="\u2605" if starred else "\u2606", font=FONT_B,
                        fg="#ff9900" if starred else MUTED, bg=bg, cursor="hand2")
        star.bind("<Button-1>", lambda e, t=t: self.toggle_side_star(t))
        star.pack(side="left", padx=(4, 2), pady=2)
        box = tk.Label(top, text="\u2713" if t["done"] else " ", width=2, font=FONT_B, fg=OK, bg=bg,
                       relief="sunken", bd=2, cursor="hand2")
        box.bind("<Button-1>", lambda e, t=t: self.toggle_side(t))
        box.pack(side="left", padx=(2, 8), pady=2)
        tk.Label(top, text=t["text"], font=("Tahoma", 11, "overstrike") if t["done"] else FONT_BIG,
                 fg=MUTED if t["done"] else TEXT, bg=bg, anchor="w", wraplength=250,
                 justify="left").pack(side="left", fill="x", expand=True)
                 
        added = t.get("added")
        if not added:
            try:
                added = int(t["id"][1:]) / 1000.0
            except:
                added = now
                
        if not t["done"] and not editing and not is_sched(t):
            age_sec = now - added
            if age_sec >= 3600:  # Only show if it's been more than an hour
                days, hours = int(age_sec // 86400), int((age_sec % 86400) // 3600)
                ptxt = "⏳ %dd %dh" % (days, hours) if days else "⏳ %dh" % hours
                tk.Label(top, text=ptxt, font=("Tahoma", 8, "italic"), fg="#c00000", bg=bg).pack(side="right", padx=4)

        if editing:
            idx = self.s["side"].index(t)
            self.btn(top, "Delete", lambda t=t: self.delete_side(t)).pack(side="right", padx=2)
            self.btn(top, "\u25bc", lambda t=t: self.move_side(t, 1),
                     disabled=(idx == len(self.s["side"]) - 1)).pack(side="right", padx=2)
            self.btn(top, "\u25b2", lambda t=t: self.move_side(t, -1), disabled=(idx == 0)).pack(side="right", padx=2)
            if is_sched(t):
                tk.Label(top, text=sched_text(t), font=("Tahoma", 8, "italic"), fg="#000080",
                         bg=bg).pack(side="right", padx=4)
        end = t.get("endAt")
        if not t["done"] and not editing:
            sub = tk.Frame(row, bg=bg)
            sub.pack(fill="x", padx=(34, 2), pady=(2, 2))
            if end and end <= now:
                b2 = tk.Frame(sub, bg=WARN, bd=1, relief="sunken")
                b2.pack(fill="x")
                tk.Label(b2, text="Time's up! Did you finish \"%s\"?" % t["text"], font=FONT, bg=WARN, anchor="w",
                         wraplength=290, justify="left").pack(fill="x", padx=6, pady=(4, 2))
                if controls:
                    br = tk.Frame(b2, bg=WARN)
                    br.pack(fill="x", padx=6, pady=(0, 6))
                    self.btn(br, "Yes, done", lambda t=t: self.finish_side(t), bold=True).pack(side="left", padx=(0, 6))
                    self.btn(br, "Not yet (+%d min)" % EXTRA_MINUTES,
                             lambda t=t: self.start_side_timer(t, EXTRA_MINUTES)).pack(side="left")
            elif end:
                lb = tk.Label(sub, font=ELAPSED_FONT, bg=bg, fg="#000080", justify="left", anchor="w")
                lb.pack(side="left")
                dyn.append((lb, lambda t=t: self.elapsed_text(t)))
                lb.config(text=self.elapsed_text(t))
                if controls:
                    self.btn(sub, "Cancel", lambda t=t: self.stop_side_timer(t)).pack(side="left", padx=8)
            elif controls:
                if self.side_pick == t["id"]:
                    r1 = tk.Frame(sub, bg=bg)
                    r1.pack(fill="x")
                    for mins, label in SIDE_TIMER_CHOICES:
                        self.btn(r1, label, lambda m=mins, t=t: self.start_side_timer(t, m)).pack(side="left", padx=(0, 4))
                    r2 = tk.Frame(sub, bg=bg)
                    r2.pack(fill="x", pady=(4, 0))
                    ce = self.entry(r2, 5)
                    ce.pack(side="left")
                    tk.Label(r2, text="min", font=FONT, bg=bg).pack(side="left", padx=3)
                    self.btn(r2, "Start", lambda t=t, ce=ce: self.start_custom_side(t, ce), bold=True).pack(side="left", padx=3)
                    self.btn(r2, "Back", self.close_side_pick).pack(side="left")
                else:
                    self.btn(sub, "I'll do it right now - time me!", lambda t=t: self.open_side_pick(t)).pack(side="left")
        tk.Frame(lst, bg=LO, height=1).pack(fill="x")

    def open_side_pick(self, t):
        self.side_pick = t["id"]
        self.render()

    def close_side_pick(self):
        self.side_pick = None
        self.render()

    def unlock_if_idle(self):
        if not self.side_running():
            self.float_locked = False

    def start_side_timer(self, t, mins):
        if t.get("startedAt") or not ASK_LABEL_ON_START:     # extending a running one, or no question wanted
            self._start_side(t, mins, None)
        else:
            self.ask_label(t["text"], lambda lab, t=t, mins=mins: self._start_side(t, mins, lab))

    def _start_side(self, t, mins, label):
        t["endAt"] = time.time() + mins * 60
        if not t.get("startedAt"):
            self.session_begin(t, label)
        self.alerted.discard(t["id"])
        self.side_pick = None
        self.float_locked = True        # auto click-through so you can get on with the work
        self.float_collapsed = False
        save(self.s)
        self.render()

    def start_custom_side(self, t, entry):
        try:
            m = float(entry.get().strip())
        except ValueError:
            return
        if m > 0:
            self.start_side_timer(t, m)

    def stop_side_timer(self, t):
        self.session_end(t, "cancelled")
        t["endAt"] = None
        self.unlock_if_idle()
        save(self.s)
        self.render()

    def finish_side(self, t):
        self.session_end(t, "done")
        t["done"], t["endAt"] = True, None
        self.unlock_if_idle()
        save(self.s)
        self.render()

    # ---- "time's up" popup in the middle of the screen ----
    def show_timeup(self, t):
        if t["id"] in self.timeups:
            return
        w = self.make_window()
        self.timeups[t["id"]] = (w, t)
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Time's up!", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=14, pady=10)
        tk.Label(body, text="\u23f0 Time's up!", font=("Tahoma", 14, "bold"), bg=FACE, fg="#c00000").pack(anchor="w")
        tk.Label(body, text="Did you finish \"%s\"?" % t["text"], font=FONT_BIG, bg=FACE, wraplength=360,
                 justify="left").pack(anchor="w", pady=(4, 10))
        r = tk.Frame(body, bg=FACE)
        r.pack(anchor="w")
        tid = t["id"]
        self.btn(r, "Yes, done", lambda: self.timeup_answer(tid, "done"), bold=True).pack(side="left", padx=(0, 6))
        self.btn(r, "Not yet (+%d min)" % EXTRA_MINUTES, lambda: self.timeup_answer(tid, "more")).pack(side="left", padx=(0, 6))
        self.btn(r, "Later", lambda: self.timeup_answer(tid, "later")).pack(side="left")
        w.update_idletasks()
        ww, hh = max(w.winfo_reqwidth(), 420), w.winfo_reqheight()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        off = 28 * (len(self.timeups) - 1)
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2 + off, max(10, (sh - hh) // 2) + off))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def close_timeup(self, tid):
        got = self.timeups.pop(tid, None)
        if got:
            try:
                got[0].destroy()
            except tk.TclError:
                pass

    def timeup_answer(self, tid, what):
        got = self.timeups.get(tid)
        self.close_timeup(tid)
        if not got:
            return
        t = got[1]
        if t not in self.s["side"]:
            return
        if what == "done":
            self.finish_side(t)
        elif what == "more":
            self.start_side_timer(t, EXTRA_MINUTES)

    def build_side_section(self, body):
        s = self.s
        rows = s["side"] if self.editing else self.side_visible_list()
        if not rows and not self.editing:
            return
        tk.Label(body, text="%s (optional - not needed to finish today)" % SIDE_TITLE, font=FONT_B, bg=FACE,
                 anchor="w").pack(fill="x", pady=(10, 2))
        lst = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
        lst.pack(fill="x")
        if not rows:
            tk.Label(lst, text="Nothing here yet.", bg=FIELD, fg=MUTED, font=FONT).pack(pady=6)
        shown = rows if self.editing else self.side_focus(rows)
        for t in shown:
            self.build_side_row(lst, t, self.editing)
        if len(shown) < len(rows):
            tk.Label(lst, text="+ %d other side quest(s) hidden for focus (unstar to show all)" % (len(rows) - len(shown)),
                     font=("Tahoma", 8), bg=FIELD, fg=MUTED).pack(pady=4)
        if self.editing:
            r = tk.Frame(body, bg=FACE)
            r.pack(fill="x", pady=(6, 0))
            self.new_side = self.entry(r, 28)
            self.new_side.pack(side="left", padx=(0, 4))
            self.new_side.bind("<Return>", lambda e: self.add_side(self.new_side, True))
            self.btn(r, "Add side quest", lambda: self.add_side(self.new_side, True), bold=True).pack(side="left")
            if any(t["done"] and not is_sched(t) for t in s["side"]):
                self.btn(r, "Clear done", self.clear_side_done).pack(side="left", padx=6)
            # optional schedule: only show this quest on certain days / from a certain time
            dr = tk.Frame(body, bg=FACE)
            dr.pack(fill="x", pady=(4, 0))
            tk.Label(dr, text="Only on:", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
            self.side_day_vars = []
            for d in DAYS:
                v = tk.IntVar(value=0)
                self.side_day_vars.append(v)
                tk.Checkbutton(dr, text=d, variable=v, font=("Tahoma", 8), bg=FACE,
                               activebackground=FACE).pack(side="left")
            tr = tk.Frame(body, bg=FACE)
            tr.pack(fill="x", pady=(0, 2))
            tk.Label(tr, text="Show from:", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
            self.side_at = self.entry(tr, 7)
            self.side_at.pack(side="left")
            tk.Label(tr, text="(like 14:00 or 2pm - optional)", font=("Tahoma", 8), bg=FACE,
                     fg=MUTED).pack(side="left", padx=4)
            tk.Label(body, text="No days ticked = shown every day. Ticked days repeat every week.",
                     font=("Tahoma", 8), bg=FACE, fg=MUTED, anchor="w").pack(fill="x")

    # ---- the "+" boost button: spins, then shows a pep line + a random inspo picture ----
    def draw_plus(self, cv, angle):
        cv.delete("all")
        cv.create_rectangle(0, 0, 23, 23, fill=FACE, outline=FACE)
        cv.create_line(0, 0, 23, 0, fill=HI)
        cv.create_line(0, 0, 0, 23, fill=HI)
        cv.create_line(23, 0, 23, 23, fill=DK)
        cv.create_line(0, 23, 23, 23, fill=DK)
        cv.create_line(22, 1, 22, 22, fill=LO)
        cv.create_line(1, 22, 22, 22, fill=LO)
        for a in (angle, angle + 90):
            rad = math.radians(a)
            dx, dy = 7 * math.cos(rad), 7 * math.sin(rad)
            cv.create_line(12 - dx, 12 - dy, 12 + dx, 12 + dy, width=3, fill=DK, capstyle="projecting")

    def boost_toggle(self, cv):
        if self.boost_anim:
            return
        opening = not self.boost_open
        start, end = (0, 45) if opening else (45, 0)
        self.boost_anim = True
        steps = 9

        def step(k=0):
            try:
                self.draw_plus(cv, start + (end - start) * k / steps)
            except tk.TclError:
                pass                      # the window was rebuilt mid-spin: just carry on
            if k < steps:
                self.root.after(22, lambda: step(k + 1))
            else:
                self.boost_anim = False
                self.boost_open = opening
                if opening:
                    self.boost_pick()
                self.render()
        step()

    def boost_pick(self):
        self.boost_text = random.choice(BOOST_LINES) if BOOST_LINES else ""
        self.boost_img = self.random_thumb((300, 170))

    def boost_again(self, e=None):
        self.boost_pick()
        self.render()

    def build_boost_panel(self, parent):
        p = tk.Frame(parent, bg=FIELD, bd=2, relief="sunken", cursor="hand2")
        p.pack(fill="x", pady=(0, 6))
        width = (self.float_size[0] if self.float_size else FLOAT_WIDTH) - 70
        kids = [tk.Label(p, text=self.boost_text, font=("Tahoma", 12, "bold"), bg=FIELD, fg="#000080",
                         wraplength=width, justify="center")]
        kids[0].pack(padx=8, pady=(8, 4))
        if self.boost_img is not None:
            kids.append(tk.Label(p, image=self.boost_img, bg=FIELD))
            kids[-1].pack(padx=8, pady=(0, 4))
        kids.append(tk.Label(p, text="(click for another)", font=("Tahoma", 7), bg=FIELD, fg=MUTED))
        kids[-1].pack(pady=(0, 4))
        for w in [p] + kids:
            w.bind("<Button-1>", self.boost_again)

    def toggle_side_star(self, t):
        was = t.get("star", False)
        for x in self.s["side"]:
            x["star"] = False
        t["star"] = not was
        if t["star"]:
            self.s["side"].remove(t)
            self.s["side"].insert(0, t)
        save(self.s)
        self.render()

    def move_side(self, t, direction):
        idx = self.s["side"].index(t)
        new = idx + direction
        if 0 <= new < len(self.s["side"]):
            self.s["side"].pop(idx)
            self.s["side"].insert(new, t)
            save(self.s)
            self.render()

    def side_focus(self, rows):
        """If a not-yet-done side quest is starred, only that one is shown (focus mode)."""
        st = [t for t in rows if t.get("star") and not t["done"]]
        return st[:1] if st else rows

    def toggle_side(self, t):
        t["done"] = not t["done"]
        if t["done"]:
            self.session_end(t, "done")
            t["endAt"] = None
            self.unlock_if_idle()
        save(self.s)
        self.render()

    def delete_side(self, t):
        self.s["side"].remove(t)
        self.unlock_if_idle()
        save(self.s)
        self.render()

    def add_side(self, entry, sched=False):
        name = entry.get().strip()
        if name:
            item = {"id": "s%d" % int(time.time() * 1000), "text": name, "done": False, "added": time.time()}
            if sched:
                try:
                    days = [i for i, v in enumerate(self.side_day_vars) if v.get()]
                    raw = self.side_at.get().strip()
                except (AttributeError, tk.TclError):
                    days, raw = [], ""
                at = parse_time(raw) if raw else None
                if raw and not at:
                    import tkinter.messagebox as mb
                    mb.showwarning("MUSTDO.EXE", "I didn't understand that time.\nTry 14:00 or 2pm.", parent=self.win)
                    return
                if days:
                    item["days"] = days
                if at:
                    item["at"] = at
            self.s["side"].append(item)
            save(self.s)
        self.render()

    def clear_side_done(self):
        self.s["side"] = [t for t in self.s["side"] if t.get("endAt") or not t["done"] or is_sched(t)]
        save(self.s)
        self.render()

    # ---- floating side-quest window ----
    def toggle_float_collapse(self):
        self.float_collapsed = not self.float_collapsed
        self.update_float()

    def float_title(self, parent, text):
        c = tk.Canvas(parent, height=24, highlightthickness=0, bd=0, bg="#000080", cursor="fleur")
        c.pack(fill="x", padx=2, pady=2)

        def paint(e):
            c.delete("all")
            w = max(e.width, 2)
            for i in range(0, w, 3):
                r = i / (w - 1)
                col = "#%02x%02x%02x" % tuple(int(NAVY1[k] + (NAVY2[k] - NAVY1[k]) * r) for k in range(3))
                c.create_rectangle(i, 0, i + 3, 24, fill=col, outline=col)
            c.create_text(8, 12, text=text, anchor="w", fill="white", font=TITLE_FONT)
            x = w - 46    # collapse / expand button (the X button is a separate window to its right)
            c.create_rectangle(x, 4, x + 18, 20, fill=FACE, outline=DK)
            c.create_text(x + 9, 12, text="+" if self.float_collapsed else "-", fill=DK, font=("Tahoma", 10, "bold"))
        c.bind("<Configure>", paint)
        up = tk.Label(c, text="\u25b2", font=("Tahoma", 8, "bold"), bg=FACE, fg=DK, relief="raised", bd=2,
                      cursor="hand2")
        up.place(relx=0.5, y=3, anchor="n", width=40, height=18)      # top middle of the box
        up.bind("<Button-1>", lambda e: self.shade_click())

        drag = {}

        def start(e):
            w = c.winfo_width()
            if w - 46 <= e.x <= w - 28 and 4 <= e.y <= 20:
                drag.clear()
                self.root.after(10, self.toggle_float_collapse)
                return
            drag["dx"], drag["dy"] = e.x_root - self.float.winfo_x(), e.y_root - self.float.winfo_y()

        def move(e):
            if "dx" not in drag:
                return
            self.float_xy = (e.x_root - drag["dx"], e.y_root - drag["dy"])
            self.float.geometry("+%d+%d" % self.float_xy)
            self.place_xwin()
        c.bind("<ButtonPress-1>", start)
        c.bind("<B1-Motion>", move)

    def place_xwin(self, y=None):
        if not self.float_xy:
            return
        x, y0 = self.float_xy
        y = y0 if y is None else y
        self.xwin.geometry("20x20+%d+%d" % (x + self.float_w - 4 - 22, y + 4 + 2))
        self.xwin.deiconify()
        self.xwin.lift()
        self.xwin.attributes("-topmost", True)

    def float_getsize(self):
        return self.float.winfo_width(), self.float.winfo_height()

    def float_setsize(self, nw, nh):
        sw, sh = self.float.winfo_screenwidth(), self.float.winfo_screenheight()
        nw, nh = max(300, min(nw, sw - 20)), max(170, min(nh, sh - 40))
        self.float_size = (nw, nh)
        self.float_w = nw
        self.float.geometry("%dx%d+%d+%d" % (nw, nh, self.float_xy[0], self.float_xy[1]))
        self.place_xwin()

    def update_float(self):
        if self.shade_anim:
            return
        listable = self.cur_mode == "done" and bool(self.side_pending())
        want = listable and not self.float_hidden
        keep = bool(self.float_hidden and not self.cue_hid_float)
        if self.s.get("floatHidden") != keep:
            self.s["floatHidden"] = keep
            save(self.s)
        self.update_shade(listable)
        if not want:
            self.float.withdraw()
            self.xwin.withdraw()
            self.float_dyn = []
            self.float_area = None
            return
        self.float_dyn = []
        frac = self.float_area.pos() if self.float_area is not None else 0.0
        w = self.float
        for c in w.winfo_children():
            c.destroy()
        self.float_area = None
        locked, collapsed = self.float_locked, self.float_collapsed
        running = self.side_running()
        rows = running if running else self.side_visible_list()    # focus mode: only the quest being timed
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.float_title(outer, SIDE_TITLE + (" [locked]" if locked else ""))
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=8, pady=6)
        sa = None
        if collapsed:
            if running:
                t = running[0]
                tk.Label(body, text=t["text"], font=FONT_BIG, bg=FACE, anchor="w", wraplength=280,
                         justify="left").pack(fill="x")
                lb = tk.Label(body, font=ELAPSED_FONT, bg=FACE, fg="#000080", anchor="w", justify="left")
                lb.pack(fill="x")
                self.float_dyn.append((lb, lambda t=t: self.elapsed_text(t)))
                lb.config(text=self.elapsed_text(t))
            else:
                pend = self.side_focus(self.side_pending())
                more = "  (+%d more)" % (len(pend) - 1) if len(pend) > 1 else ""
                tk.Label(body, text="Next: %s%s" % (pend[0]["text"] if pend else "None", more),
                         font=FONT_BIG, bg=FACE, anchor="w", wraplength=280, justify="left").pack(side="left", fill="x")
            
            if any(t["done"] for t in self.s["side"]):
                self.btn(body, "Clear Done", self.clear_side_done).pack(side="right", padx=4)
        else:
            bottom = tk.Frame(body, bg=FACE)
            bottom.pack(side="bottom", fill="x")
            frame = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
            frame.pack(side="top", fill="both", expand=True)
            sa = ScrollArea(frame, FIELD)
            sa.pack(fill="both", expand=True)
            shown = rows if running else self.side_focus(rows)
            for t in shown:
                self.build_side_row(sa.inner, t, False, not locked, self.float_dyn)
            if len(shown) < len(rows):
                tk.Label(sa.inner, text="+ %d other side quest(s) hidden for focus (unstar to show all)"
                         % (len(rows) - len(shown)), font=("Tahoma", 8), bg=FIELD, fg=MUTED).pack(pady=4)
            
            if self.boost_open:
                self.build_boost_panel(bottom)

            if not locked and not running:
                r = tk.Frame(bottom, bg=FACE)
                r.pack(fill="x", pady=(6, 0))
                e = self.entry(r, 20)
                e.pack(side="left", padx=(0, 4))
                e.bind("<Return>", lambda ev, e=e: self.add_side(e))
                self.btn(r, "Add", lambda e=e: self.add_side(e), bold=True).pack(side="left")

            r2 = tk.Frame(bottom, bg=FACE)
            r2.pack(fill="x", pady=(6, 0))
            self.btn(r2, "Open full list", lambda: self.handle("open")).pack(side="left", padx=(0, 4))
            self.btn(r2, "Edit", lambda: self.handle("edit")).pack(side="left", padx=(0, 4))
            
            self.inspo_button(r2).pack(side="left", padx=(4, 0))
            self.btn(r2, "Record", lambda: self.handle("cue_toggle")).pack(side="left", padx=(4, 0))
            
            if any(t["done"] for t in self.s["side"]):
                self.btn(r2, "Clear done", self.clear_side_done, bold=True).pack(side="right")
                
            hint = ("Click-through ON (Alt+H to unlock)  |  Alt+C hide" if locked
                    else "Alt+H click-through  |  Alt+C hide  |  drag top bar")
            hr = tk.Frame(bottom, bg=FACE)
            hr.pack(fill="x", pady=(4, 0))
            pc = tk.Canvas(hr, width=24, height=24, bg=FACE, highlightthickness=0, cursor="hand2")
            pc.pack(side="left", padx=(0, 6))
            self.draw_plus(pc, 45 if self.boost_open else 0)
            pc.bind("<Button-1>", lambda e, pc=pc: self.boost_toggle(pc))
            if not locked:
                ResizeGrip(hr, self.float_getsize, self.float_setsize).pack(side="right")
            self.build_pomo_mini(hr, "float")
            tk.Label(bottom, text=hint, font=("Tahoma", 7), fg=MUTED, bg=FACE, anchor="w").pack(fill="x")
        self.float_area = sa
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww = self.float_size[0] if self.float_size else FLOAT_WIDTH
        if collapsed or not self.float_size:
            if sa is not None:
                sa.canvas.config(height=max(70, min(sa.inner.winfo_reqheight(), FLOAT_LIST_MAX_H)))
                w.update_idletasks()
            hh = w.winfo_reqheight()
        else:
            hh = self.float_size[1]
        if self.float_xy is None:
            self.float_xy = ((sw - ww) // 2, max(10, (sh - hh) // 2 - 20))
        self.float_w = ww
        w.geometry("%dx%d+%d+%d" % (ww, hh, self.float_xy[0], self.float_xy[1]))
        if sa is not None:
            sa.restore(frac)
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        w.attributes("-alpha", LOCK_OPACITY if locked else 1.0)
        self.set_click_through(w, locked)
        self.place_xwin()

    def hide_float(self):
        if not self.float_hidden:
            self.shade_click()

    # ---- Fun timer + fun bank (tiny, bottom right of the box / checklist) ----
    def pomo_state(self):
        p = self.s.setdefault("pomo", {})
        for k, v in (("running", False), ("end", 0), ("left", 0), ("count", 0), ("snoozes", 0),
                     ("hidden", False), ("bank", 0.0), ("fun_started", 0)):
            p.setdefault(k, v)
        if p.get("phase") != "fun":                  # older saves had a focus countdown: it's gone now
            p["phase"], p["running"], p["left"] = "fun", False, 0
        return p

    def pomo_fun_min(self):
        """How long a fun block is: whatever is in your fun bank (5 to FUN_MAX_MIN minutes)."""
        b = self.pomo_state().get("bank", 0.0)
        return int(max(FUN_MIN_BLOCK, min(FUN_MAX_MIN, round(b))))

    def pomo_charge(self, upto):
        """Take the fun minutes you actually used out of the bank, and log them."""
        p = self.pomo_state()
        st = p.get("fun_started") or 0
        if st:
            mins = max(0.0, (upto - st) / 60)
            p["bank"] = p.get("bank", 0.0) - mins
            if mins >= 1:
                self.log_add("fun", "Fun time", st, upto, "fun")
        p["fun_started"] = 0

    def pomo_start_fun(self, minutes=None, snooze=False):
        p = self.pomo_state()
        now = time.time()
        mins = minutes if minutes is not None else self.pomo_fun_min()
        p["running"], p["end"], p["left"], p["fun_started"] = True, now + mins * 60, int(mins * 60), now
        if not snooze:
            p["snoozes"] = 0
        self.pomo_warned = False
        self.pomo_close_alert()
        save(self.s)
        self.pomo_sync_quiet()
        self.pomo_refresh(now)

    def pomo_stop_fun(self):
        p = self.pomo_state()
        now = time.time()
        self.pomo_charge(now)
        p["running"], p["left"] = False, 0
        self.pomo_close_alert()
        save(self.s)
        self.pomo_sync_quiet()
        self.pomo_refresh(now)

    def pomo_toggle(self):
        if self.pomo_state()["running"]:
            self.pomo_stop_fun()
        else:
            self.pomo_start_fun()

    def pomo_snooze(self):
        p = self.pomo_state()
        p["snoozes"] = p.get("snoozes", 0) + 1
        self.pomo_start_fun(minutes=POMO_SNOOZE_MIN, snooze=True)

    def pomo_finish(self):
        p = self.pomo_state()
        self.pomo_charge(p["end"])
        p["running"], p["left"] = False, 0
        self.pomo_warned = False
        save(self.s)
        self.pomo_sync_quiet()
        self.notify()
        self.show_pomo_alert("fun_over")

    def pomo_sync_quiet(self):
        """While fun time is running, the 'are you working?' nag stays quiet (read in peace!)."""
        p = self.pomo_state()
        if p["running"]:
            self.nag_quiet_until = max(self.nag_quiet_until, p["end"])
            self.pomo_quiet_val = self.nag_quiet_until
        elif self.pomo_quiet_val is not None:
            if self.nag_quiet_until == self.pomo_quiet_val:
                self.nag_quiet_until = 0
            self.pomo_quiet_val = None

    def pomo_refresh(self, now):
        p = self.pomo_state()
        running = p["running"]
        left = max(0, int(math.ceil(p["end"] - now))) if running else 0
        warn = running and left <= POMO_WARN_SEC
        bank = int(round(p.get("bank", 0.0)))
        if running:
            txt, col = "til " + clock(p["end"]), ("#c00000" if warn else "#006400")
        elif bank < 0:
            txt, col = "owe %dm" % -bank, "#c00000"
        else:
            txt, col = "bank %dm" % bank, "#000080"
        flash = bool(warn and int(now) % 2)
        for key, m in list(self.pomo_minis.items()):
            try:
                m["time"].config(text=txt, fg=col, bg="#ffd0d0" if flash else FACE)
                m["go"].config(text="End" if running else "Fun")
            except tk.TclError:
                self.pomo_minis.pop(key, None)
        self.shade_refresh()

    def build_pomo_mini(self, parent, key):
        """[Fun] bank 20m   ->   [End] til 3:10 PM   (tiny, bottom right)"""
        f = tk.Frame(parent, bg=FACE)
        f.pack(side="right", padx=(0, 4))
        go = tk.Button(f, text="Fun", command=self.pomo_toggle, font=("Tahoma", 7, "bold"), width=4, bg=FACE,
                       activebackground=FACE, relief="raised", bd=2, padx=2, pady=0, cursor="hand2")
        go.pack(side="left", padx=(0, 4))
        tl = tk.Label(f, text="bank 0m", font=("Courier New", 9, "bold"), bg=FACE, fg="#000080")
        tl.pack(side="left")
        self.pomo_minis[key] = {"time": tl, "go": go}
        self.pomo_refresh(time.time())

    def pomo_tick(self, now):
        try:
            p = self.pomo_state()
            if p["running"] and now - p["end"] > 600:      # app was closed for ages: settle up quietly
                self.pomo_charge(p["end"])
                p["running"] = False
                save(self.s)
            elif p["running"] and p["end"] <= now:
                self.pomo_finish()
            elif p["running"] and p["end"] - now <= POMO_WARN_SEC and not self.pomo_warned:
                self.pomo_warned = True                     # one minute of fun left: heads-up beep
                self.notify()
            self.pomo_sync_quiet()
            self.pomo_refresh(now)
            if self.pomo_alert is not None:
                self.pomo_alert_hd.config(bg="#ff4040" if int(now) % 2 else "#ffe000")
                if int(now) % POMO_REPEAT_SEC == 0:
                    self.notify()                           # keeps beeping until you answer
        except Exception:
            pass

    def show_pomo_alert(self, kind="fun_over"):
        self.pomo_close_alert()
        self.pomo_alert_kind = kind
        w = self.pomo_alert = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Fun time's over!", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=14, pady=12)
        self.pomo_alert_hd = tk.Label(body, text="FUN TIME'S OVER!", font=("Courier New", 24, "bold"),
                                      bg="#ffe000", fg="#000000", relief="sunken", bd=2, padx=24, pady=10)
        self.pomo_alert_hd.pack(fill="x")
        sub = random.choice(BOOST_LINES) if BOOST_LINES else "Back to work!"
        tk.Label(body, text=sub, font=("Tahoma", 12, "bold"), bg=FACE, fg="#000080", wraplength=380,
                 justify="center").pack(pady=(10, 4))
        bank = int(round(self.pomo_state().get("bank", 0.0)))
        tk.Label(body, text="Fun bank: %s" % ("empty - earn more by starting a task" if bank <= 0 else "%d min left" % bank),
                 font=("Tahoma", 9), bg=FACE, fg=MUTED).pack(pady=(0, 6))
        self.pomo_img = self.random_thumb((300, 170))
        if self.pomo_img is not None:
            tk.Label(body, image=self.pomo_img, bg=FACE).pack(pady=(0, 6))
        br = tk.Frame(body, bg=FACE)
        br.pack(pady=(6, 0))
        self.btn(br, "Back to work!", self.pomo_close_alert, bold=True).pack(side="left", padx=4)
        left_snooze = POMO_MAX_SNOOZES - self.pomo_state().get("snoozes", 0)
        self.btn(br, "%d more minutes" % POMO_SNOOZE_MIN, self.pomo_snooze,
                 disabled=left_snooze <= 0).pack(side="left", padx=4)
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww, hh = max(w.winfo_reqwidth(), 440), w.winfo_reqheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, max(10, (sh - hh) // 2 - 40)))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def pomo_close_alert(self):
        try:
            if self.pomo_alert is not None:
                self.pomo_alert.destroy()
        except tk.TclError:
            pass
        self.pomo_alert = None
        self.pomo_alert_kind = None
        self.pomo_img = None

    def random_thumb(self, box=(300, 170)):
        """A random still picture from the inspo folder (or None)."""
        folder = self.inspo_folder()
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        ok = {".png", ".gif"} | ({".jpg", ".jpeg", ".webp", ".bmp"} if self.have_pil() else set())
        files = [n for n in names if os.path.splitext(n)[1].lower() in ok]
        random.shuffle(files)
        for f in files[:6]:
            img = self.load_thumb(os.path.join(folder, f), box)
            if img is not None:
                return img
        return None

    # ---- the top-of-screen arrow: one click slides the list away / back ----
    # ---- sessions: what you were doing, since when, for how long ----
    def session_start(self, t):
        st = t.get("startedAt")
        if not st and t.get("endAt") and t.get("mins"):      # started before this update: estimate it
            st = t["endAt"] - t["mins"] * 60
        return st

    def work_text(self, t):
        lab = t.get("label") or t["text"]
        lab = lab if len(lab) <= 26 else lab[:25] + "\u2026"
        st = self.session_start(t)
        return "%s - since %s (%s)" % (lab, clock(st), fmt_elapsed(time.time() - st)) if st else lab

    def elapsed_text(self, t):
        st = self.session_start(t)
        if not st:
            return "\u23f3 In progress"
        s = "\u23f3 Started %s - %s" % (clock(st), fmt_elapsed(time.time() - st))
        lab = t.get("label")
        if lab and lab != t["text"]:
            s += "\n   (%s)" % (lab if len(lab) <= 40 else lab[:39] + "\u2026")
        return s

    def session_begin(self, t, label):
        t["startedAt"] = time.time()
        t["label"] = (label or "").strip() or t["text"]

    def session_end(self, t, status):
        """Log the session, pay the fun bank, count towards the 'what did I do' recap."""
        st = t.get("startedAt")
        if not st:
            return
        now = time.time()
        label = t.get("label") or t["text"]
        t["startedAt"], t["label"] = None, None
        mins = (now - st) / 60
        if mins < 1:
            return                                           # accidental click: don't log it
        self.log_add("focus", label, st, now, status)
        p = self.pomo_state()
        p["bank"] = p.get("bank", 0.0) + min(mins, FOCUS_CREDIT_CAP_MIN) * FUN_PER_FOCUS_MIN
        self.s["recapN"] = self.s.get("recapN", 0) + 1
        if self.s["recapN"] >= RECAP_EVERY:
            self.s["recapN"] = 0
            self.recap_pending = "today"

    def log_add(self, kind, text, start, end, status):
        self.s.setdefault("log", []).append({"k": kind, "t": text, "s": start, "e": end, "x": status})
        save(self.s)

    def set_label(self, t, label):
        t["label"] = (label or "").strip() or t["text"]
        save(self.s)
        self.render()

    # ---- "what are you doing?" box shown when you start something ----
    def ask_label(self, default, callback, title="MUSTDO.EXE - What are you doing?"):
        self.close_label()
        self.label_cb = callback
        w = self.label_win = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, title, draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        tk.Label(body, text="One line: what exactly are you doing?   (Enter = go, Esc = cancel)", font=FONT,
                 bg=FACE, anchor="w").pack(fill="x")
        e = self.label_entry = self.entry(body, 46)
        e.pack(fill="x", pady=(6, 6))
        e.insert(0, default)
        e.select_range(0, "end")
        e.bind("<Return>", lambda ev: self.label_ok())
        e.bind("<Escape>", lambda ev: self.close_label())
        w.bind("<Escape>", lambda ev: self.close_label())
        br = tk.Frame(body, bg=FACE)
        br.pack(fill="x", pady=(6, 0))
        self.btn(br, "Start", self.label_ok, bold=True).pack(side="left", padx=(0, 6))
        self.btn(br, "Cancel", self.close_label).pack(side="left")
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww, hh = max(w.winfo_reqwidth(), 440), w.winfo_reqheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, sh // 4))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        w.focus_force()
        e.focus_force()
        w.after(80, lambda: self.label_entry.focus_force() if self.label_entry is not None else None)

    def label_ok(self):
        try:
            txt = self.label_entry.get().strip()
        except (AttributeError, tk.TclError):
            return
        cb = self.label_cb
        self.close_label()
        if cb:
            cb(txt or None)

    def close_label(self):
        try:
            if self.label_win is not None:
                self.label_win.destroy()
        except tk.TclError:
            pass
        self.label_win = self.label_cb = self.label_entry = None

    # ---- recaps: "what did I do today" every RECAP_EVERY sessions, and a weekly one on Sunday morning ----
    def popups_busy(self, now):
        return (self.cue_win is not None or self.pomo_alert is not None or self.nag_open
                or self.morning_win is not None or self.nudge is not None or self.shade_anim
                or self.qs_win is not None or self.idea_win is not None or self.label_win is not None
                or self.recap_win is not None or now < self.popup_quiet_until)

    def recap_tick(self, now):
        try:
            if self.pomo_state()["running"] or self.popups_busy(now):
                return
            kind = self.recap_pending
            if kind is None and WEEK_RECAP_ON_SUNDAY:
                d = _day_now()
                wk = "%d-W%02d" % tuple(d.isocalendar())[:2]
                if (d.weekday() == 6 and dt.datetime.now().hour < 12 and self.s.get("weekRecap") != wk
                        and self.s.get("morning") == today()):
                    self.s["weekRecap"] = wk
                    save(self.s)
                    kind = "week"
            if kind is not None:
                self.recap_pending = None
                self.show_recap(kind)
        except Exception:
            pass

    def recap_stats(self, d0, d1):
        days = {}
        for e in self.s.get("log", []):
            d = day_of(e["s"])
            if d0 <= d <= d1:
                dd = days.setdefault(d, {"focus": 0.0, "fun": 0.0, "n": 0, "items": []})
                mins = (e["e"] - e["s"]) / 60
                if e["k"] == "focus":
                    dd["focus"] += mins
                    dd["n"] += 1
                    dd["items"].append(e)
                else:
                    dd["fun"] += mins
        return days

    def show_recap(self, kind):
        if self.recap_win is not None:
            return
        d1 = day_of(time.time())
        d0 = d1 if kind == "today" else d1 - dt.timedelta(days=6)
        days = self.recap_stats(d0, d1)
        focus = sum(v["focus"] for v in days.values())
        fun = sum(v["fun"] for v in days.values())
        n = sum(v["n"] for v in days.values())
        w = self.recap_win = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - " + ("Today so far" if kind == "today" else "Your week"), draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        tk.Label(body, text="TODAY SO FAR" if kind == "today" else "YOUR WEEK", font=("Courier New", 22, "bold"),
                 bg="#34b4f5", fg="#ffffff", relief="sunken", bd=2, padx=20, pady=6).pack(fill="x")
        bank = int(round(self.pomo_state().get("bank", 0.0)))
        tk.Label(body, text="Focus: %s in %d session%s     Fun: %s     Fun bank: %d min"
                 % (fmt_elapsed(focus * 60), n, "" if n == 1 else "s", fmt_elapsed(fun * 60), bank),
                 font=FONT_B, bg=FACE, wraplength=440, justify="center").pack(pady=(8, 6))
        bottom = tk.Frame(body, bg=FACE)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.btn(bottom, "Nice!", self.close_recap, bold=True).pack()
        area = ScrollArea(body, FIELD)
        area.pack(side="top", fill="both", expand=True)
        rows = []
        if kind == "today":
            for e in sorted(days.get(d1, {}).get("items", []), key=lambda x: x["s"]):
                rows.append("%s   %s   %s%s" % (clock(e["s"]), fmt_elapsed(e["e"] - e["s"]), e["t"],
                                               "   \u2713" if e.get("x") == "done" else ""))
        else:
            d = d0
            while d <= d1:
                v = days.get(d)
                rows.append("%s   %s" % (d.strftime("%a %d %b"), "no activity" if not v else
                            "focus %s (%d)   fun %s" % (fmt_elapsed(v["focus"] * 60), v["n"], fmt_elapsed(v["fun"] * 60))))
                d += dt.timedelta(days=1)
            tops = {}
            for v in days.values():
                for e in v["items"]:
                    k = e["t"].strip().lower()
                    name, tot = tops.get(k, (e["t"], 0.0))
                    tops[k] = (name, tot + (e["e"] - e["s"]) / 60)
            if tops:
                rows.append("")
                rows.append("Most time on:")
                for name, tot in sorted(tops.values(), key=lambda x: -x[1])[:5]:
                    rows.append("   %s  (%s)" % (name, fmt_elapsed(tot * 60)))
        if not rows or (kind == "today" and not days.get(d1)):
            rows = ["Nothing logged yet - start a task and it shows up here."]
        for r in rows:
            tk.Label(area.inner, text=r, font=FONT, bg=FIELD, anchor="w", justify="left",
                     wraplength=430).pack(fill="x", padx=8, pady=1)
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        area.canvas.config(height=max(80, min(area.inner.winfo_reqheight(), sh - 380)))
        w.update_idletasks()
        ww, hh = max(w.winfo_reqwidth(), 500), min(w.winfo_reqheight(), sh - 40)
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, max(10, (sh - hh) // 2)))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def close_recap(self):
        try:
            if self.recap_win is not None:
                self.recap_win.destroy()
        except tk.TclError:
            pass
        self.recap_win = None
        self.popup_quiet_until = time.time() + 60

    # ---- the corner bar can be dragged (position remembered) ----
    def pill_drag(self, *roots):
        p = self.pill
        drag = {}

        def clamp(x, y):
            return (max(0, min(x, p.winfo_screenwidth() - p.winfo_width())),
                    max(0, min(y, p.winfo_screenheight() - p.winfo_height())))

        def press(e):
            drag.update(x=e.x_root, y=e.y_root, px=p.winfo_x(), py=p.winfo_y(), moved=False)

        def move(e):
            if not drag:
                return
            dx, dy = e.x_root - drag["x"], e.y_root - drag["y"]
            if abs(dx) + abs(dy) > 4:
                drag["moved"] = True
            if drag["moved"]:
                p.geometry("+%d+%d" % clamp(drag["px"] + dx, drag["py"] + dy))

        def release(e):
            if drag and drag.get("moved"):
                self.s["pillPos"] = [p.winfo_x(), p.winfo_y()]
                save(self.s)
            drag.clear()
        targets = []
        for r in roots:
            targets.append(r)
            targets += [c for c in r.winfo_children() if isinstance(c, tk.Label)]
        for wd in targets:
            wd.bind("<ButtonPress-1>", press)
            wd.bind("<B1-Motion>", move)
            wd.bind("<ButtonRelease-1>", release)

    # ---- "what's left" reminder: slides out of the down-arrow tab every couple of hours while the box is hidden ----
    def shade_rect(self):
        """(x, width) of the down-arrow tab at the top edge of the screen."""
        sw = self.shade.winfo_screenwidth()
        w = self.shade_w
        cx = (self.float_xy[0] + self.float_w // 2) if self.float_xy else sw // 2
        return min(max(0, cx - w // 2), max(0, sw - w)), w

    def soft_beep(self):
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass

    def nudge_items(self):
        """Unfinished side quests: starred first, then ones with a timer, then oldest first."""
        def key(t):
            return (0 if t.get("star") else (1 if t.get("endAt") else 2), t.get("added", 0))
        return sorted(self.side_pending(), key=key)

    def nudge_tick(self, now):
        try:
            if not NUDGE_ON:
                return
            tab_up = self.shade.state() == "normal" and self.float_hidden
            if tab_up and not self.nudge_was_hidden:
                self.nudge_next = max(self.nudge_next, now + 120)      # a short grace right after you hide the box
            self.nudge_was_hidden = tab_up
            if not tab_up or self.nudge is not None or now < self.nudge_next:
                return
            p = self.pomo_state()
            busy = p["running"] or self.popups_busy(now)
            if busy:
                return                                                  # stay quiet; try again next second
            self.nudge_next = now + NUDGE_EVERY_MIN * 60
            items = self.nudge_items()
            if items:
                self.nudge_show(items)
        except Exception:
            pass

    def nudge_show(self, items):
        n = len(items)
        shown = min(n, NUDGE_MAX_ITEMS)
        steps = [("%d side quest%s left" % (n, "" if n == 1 else "s"), NUDGE_COUNT_SEC, True)]
        for k, t in enumerate(items[:shown]):
            txt = t["text"] if len(t["text"]) <= 34 else t["text"][:33] + "\u2026"
            steps.append(("%d/%d  %s" % (k + 1, shown, txt), NUDGE_ITEM_SEC, False))
        if n > shown:
            steps.append(("+%d more" % (n - shown), 1.5, False))
        tx, tw = self.shade_rect()
        sw = self.shade.winfo_screenwidth()
        side = "right" if tx + tw + NUDGE_WIDTH <= sw else "left"
        w = self.nudge_win = self.make_window()
        frame = tk.Frame(w, bg=DK)
        frame.pack(fill="both", expand=True)
        lbl = tk.Label(frame, text=steps[0][0], font=("Tahoma", 9, "bold"), bg="#ffffe1", fg=TEXT, anchor="w",
                       padx=8, cursor="hand2")
        lbl.pack(fill="both", expand=True, padx=1, pady=1)
        self.nudge = {"steps": steps, "i": 0, "t": 0.0, "phase": "out", "hover": False, "side": side,
                      "lbl": lbl, "tx": tx, "tw": tw}
        for wd in (w, frame, lbl):
            wd.bind("<Enter>", lambda e: self.nudge.update(hover=True) if self.nudge else None)
            wd.bind("<Leave>", lambda e: self.nudge.update(hover=False) if self.nudge else None)
            wd.bind("<Button-1>", lambda e: self.nudge_open())
            wd.bind("<Button-3>", lambda e: self.nudge_kill())
        w.geometry("1x%d+%d+0" % (NUDGE_H, tx + tw if side == "right" else tx - 1))
        w.deiconify()
        w.attributes("-topmost", True)
        w.lift()
        if NUDGE_BEEP:
            self.soft_beep()
        self.nudge_loop()

    def nudge_place(self, cur_w):
        n = self.nudge
        cur_w = max(1, cur_w)
        x = n["tx"] + n["tw"] if n["side"] == "right" else n["tx"] - cur_w
        self.nudge_win.geometry("%dx%d+%d+0" % (cur_w, NUDGE_H, x))

    def nudge_loop(self):
        n = self.nudge
        if n is None:
            return
        try:
            if self.shade.state() != "normal" or not self.float_hidden:
                self.nudge_kill()                                       # the box came back: nothing to announce
                return
            dt = 0.033
            lbl = n["lbl"]
            if n["phase"] == "out":
                n["t"] += dt
                f = min(1.0, n["t"] / 0.3)
                self.nudge_place(int(NUDGE_WIDTH * (1 - (1 - f) ** 3)))
                if f >= 1.0:
                    n["phase"], n["t"] = "show", 0.0
            elif n["phase"] == "show":
                if not n["hover"]:
                    n["t"] += dt
                text, dur, flash = n["steps"][n["i"]]
                if flash and n["t"] < 1.0:
                    lbl.config(bg="#ffe000" if int(n["t"] / 0.15) % 2 == 0 else "#ff6060")
                else:
                    lbl.config(bg="#ffffe1")
                if n["t"] >= dur:
                    n["i"] += 1
                    n["t"] = 0.0
                    if n["i"] >= len(n["steps"]):
                        n["phase"] = "in"
                    else:
                        lbl.config(text=n["steps"][n["i"]][0], bg="#ffffe1")
            else:
                n["t"] += dt
                f = min(1.0, n["t"] / 0.25)
                self.nudge_place(int(NUDGE_WIDTH * (1 - f ** 2)))
                if f >= 1.0:
                    self.nudge_kill()
                    return
            self.nudge_after = self.root.after(33, self.nudge_loop)
        except tk.TclError:
            self.nudge_kill()

    def nudge_open(self):
        self.nudge_kill()
        self.shade_click()                                              # click the banner = bring the box back

    def nudge_kill(self):
        if self.nudge is not None:
            self.popup_quiet_until = time.time() + 60                   # popups take turns
        try:
            if self.nudge_after is not None:
                self.root.after_cancel(self.nudge_after)
        except (tk.TclError, ValueError):
            pass
        self.nudge_after = None
        self.nudge = None
        try:
            if self.nudge_win is not None:
                self.nudge_win.destroy()
        except tk.TclError:
            pass
        self.nudge_win = None

    def shade_set_text(self):
        txt = "\u25bc"
        p = self.pomo_state()
        if ARROW_SHOWS_TIME and p["running"]:
            txt += " %02d:%02d" % divmod(max(0, int(math.ceil(p["end"] - time.time()))), 60)
        self.shade_lbl.config(text=txt)
        self.shade_w = 44 if len(txt) == 1 else 92

    def place_shade(self):
        """The down-arrow tab: top edge of the screen, right above where the box was."""
        sh = self.shade
        try:
            if sh.state() != "normal":
                return
            x, w = self.shade_rect()
            sh.geometry("%dx%d+%d+0" % (w, NUDGE_H, x))
            sh.lift()
        except tk.TclError:
            pass

    def shade_refresh(self):
        try:
            if self.shade.state() != "normal":
                return
            self.shade_set_text()
            self.place_shade()
        except tk.TclError:
            pass

    def update_shade(self, listable):
        sh = self.shade
        if (not listable or not self.float_hidden
                or (HIDE_LIST_WHILE_RECORDING and self.cue_win is not None)):
            sh.withdraw()                  # box is showing: its own up-arrow button is inside it
            return
        self.shade_set_text()
        sh.deiconify()
        sh.attributes("-topmost", True)
        self.place_shade()

    def shade_click(self, e=None):
        if self.shade_anim:
            return
        if not (self.cur_mode == "done" and self.side_pending()):
            self.float_hidden = not self.float_hidden       # nothing to show right now: just remember the choice
            self.update_float()
            return
        if self.float_hidden:                                # bring the list back: slide it down from the top
            self.float_hidden = False
            self.update_float()
            self.slide_float(False)
        else:                                                # slide it up and away
            self.slide_float(True)

    def slide_float(self, hide):
        w = self.float
        try:
            w.update_idletasks()
            x, y0 = self.float_xy
            hh = w.winfo_height()
        except (TypeError, tk.TclError):
            if hide:
                self.float_hidden = True
                self.update_float()
            return
        off = -(hh + 6)
        steps = 9
        self.shade_anim = True

        def step(k=1):
            f = k / steps
            y = int(y0 + (off - y0) * f) if hide else int(off + (y0 - off) * f)
            try:
                w.geometry("+%d+%d" % (x, y))
                self.place_xwin(y)
            except tk.TclError:
                pass
            if k < steps:
                self.root.after(18, lambda: step(k + 1))
            else:
                self.shade_anim = False
                if hide:
                    self.float_hidden = True
                    self.update_float()
        if not hide:
            w.geometry("+%d+%d" % (x, off))
            self.place_xwin(off)
        step()

    def set_click_through(self, w, on):
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.windll.user32
            u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
            i = w.winfo_id()
            h = u.GetParent(i) or i
            st = u.GetWindowLongW(h, -20)          # GWL_EXSTYLE
            st = (st | 0x80000 | 0x20) if on else (st & ~0x20)   # LAYERED + TRANSPARENT (click-through)
            u.SetWindowLongW(h, -20, st)
        except Exception:
            pass

    # ---- global hotkeys (Windows) ----
    def start_hotkeys(self):
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
        except Exception:
            return
        q = self.cmds

        def run():
            try:
                user32.RegisterHotKey(None, 1, 0x1 | 0x4000, 0x48)   # Alt+H
                user32.RegisterHotKey(None, 2, 0x1 | 0x4000, 0x43)   # Alt+C
                user32.RegisterHotKey(None, 3, 0x1 | 0x4000, ord(QUICK_IDEA_KEY.upper()))   # Alt+N quick idea
                user32.RegisterHotKey(None, 4, 0x1 | 0x4000, ord(CUE_KEY.upper()))          # Alt+R cue cards
                user32.RegisterHotKey(None, 5, 0x1 | 0x4000, 0x22)                          # Alt+PageDown next cue
                user32.RegisterHotKey(None, 6, 0x1 | 0x4000, 0x21)                          # Alt+PageUp previous cue
                user32.RegisterHotKey(None, 7, 0x1 | 0x4000, ord(QUICK_SIDE_KEY.upper()))   # Alt+S quick side quest
                user32.RegisterHotKey(None, 8, 0x1 | 0x4000, ord(POMO_KEY.upper()))         # Alt+P start / pause timer
                msg = wintypes.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == 0x0312:
                        q.put({1: "side_lock", 2: "side_hide", 3: "quick_idea", 4: "cue_toggle", 5: "cue_next", 6: "cue_prev",
                                7: "quick_side", 8: "pomo_toggle"}.get(msg.wParam, "side_hide"))
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    # ---- "are you working?" reminder ----
    def fg_title(self):
        try:
            import ctypes
            u = ctypes.windll.user32
            h = u.GetForegroundWindow()
            n = u.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, buf, n + 1)
            return buf.value
        except Exception:
            return ""

    def check_distraction(self, now):
        if not DISTRACT_CHECK:
            return
        dailies_left = not self.all_done()
        side_on = bool(self.side_running())
        if self.nag_open:   # close it if it no longer applies
            if (self.nag_kind == "work" and not dailies_left) or (self.nag_kind == "inspo" and (dailies_left or not side_on)):
                self.close_nag(0)
            return
        if now < self.nag_quiet_until or self.natural_mode() in ("class", "skip"):
            return
        if dailies_left:
            kind = "work"      # dailies unfinished: plain "are you working?"
        elif side_on:
            kind = "inspo"     # side-quest timer running: picture + quote
        else:
            return
        title = self.fg_title().lower()
        for pat, name in DISTRACTIONS:
            if re.search(pat, title):
                self.show_nag(name, kind)
                return

    def have_pil(self):
        try:
            from PIL import Image, ImageTk  # noqa: F401
            return True
        except Exception:
            return False

    def load_frames(self, path):
        """Return (frames, delays_ms) for a png/gif/jpg, shrunk to fit INSPO_MAX. Animated gifs give many frames."""
        mw, mh = INSPO_MAX
        try:
            from PIL import Image, ImageTk
            img = Image.open(path)
            n = getattr(img, "n_frames", 1)
            step = max(1, n // 100)
            w, h = img.size
            sc = min(1.0, mw / w, mh / h)
            size = (max(1, int(w * sc)), max(1, int(h * sc)))
            frames, delays = [], []
            for i in range(0, n, step):
                img.seek(i)
                fr = img.convert("RGBA").resize(size, Image.LANCZOS)
                frames.append(ImageTk.PhotoImage(fr, master=self.root))
                delays.append(max(30, int(img.info.get("duration", 80))) * step)
            return frames, delays
        except ImportError:
            pass
        except Exception:
            return None
        try:  # no Pillow: Tk can read png and gif by itself
            gif = path.lower().endswith(".gif")
            frames = []
            for i in range(120):
                try:
                    fr = tk.PhotoImage(master=self.root, file=path, format=("gif -index %d" % i) if gif else "png")
                except tk.TclError:
                    break
                frames.append(fr)
                if not gif:
                    break
            if not frames:
                return None
            k = max(1, -(-frames[0].width() // mw), -(-frames[0].height() // mh))
            if k > 1:
                frames = [f.subsample(k) for f in frames]
            return frames, [80] * len(frames)
        except Exception:
            return None

    def inspo_folder(self):
        """The 'inspo' folder next to this file. If it has no pictures, fall back to the folder this file is in."""
        exts = (".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp")
        here = os.path.dirname(os.path.abspath(__file__))
        for d in (INSPO_DIR, here):
            try:
                if any(n.lower().endswith(exts) for n in os.listdir(d)):
                    return d
            except OSError:
                pass
        return INSPO_DIR

    def quote_lines(self, path, names, folder):
        """All quote lines from the .txt that belongs to a picture (akko.png -> akko.txt / akko.png.txt)."""
        base = os.path.splitext(os.path.basename(path))[0].lower()
        full = os.path.basename(path).lower()
        wanted = (base + ".txt", full + ".txt", base + ".txt.txt")
        for n in names:
            if n.lower() in wanted:
                try:
                    with open(os.path.join(folder, n), "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                text = None
                for enc in ("utf-8-sig", "utf-16", "cp1252"):
                    try:
                        text = raw.decode(enc)
                        break
                    except (UnicodeError, ValueError):
                        text = None
                if text is None:
                    continue
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                if lines:
                    return lines
        return []

    def pick_inspo(self):
        """Random picture from the inspo folder + a quote from its same-name .txt file."""
        folder = self.inspo_folder()
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        ok = {".png", ".gif"} | ({".jpg", ".jpeg", ".webp", ".bmp"} if self.have_pil() else set())
        files = [n for n in names if os.path.splitext(n)[1].lower() in ok]
        random.shuffle(files)
        for f in files:   # try until one loads
            path = os.path.join(folder, f)
            got = self.load_frames(path)
            if not got:
                continue
            lines = self.quote_lines(path, names, folder)
            return got, random.choice(lines) if lines else random.choice(DEFAULT_QUOTES)
        return None, random.choice(DEFAULT_QUOTES)

    def load_thumb(self, path, box=(230, 150)):
        """One small still image (first frame) for the gallery."""
        mw, mh = box
        try:
            from PIL import Image, ImageTk
            img = Image.open(path).convert("RGBA")
            img.thumbnail((mw, mh), Image.LANCZOS)
            return ImageTk.PhotoImage(img, master=self.root)
        except ImportError:
            pass
        except Exception:
            return None
        try:
            gif = path.lower().endswith(".gif")
            fr = tk.PhotoImage(master=self.root, file=path, format="gif -index 0" if gif else "png")
            k = max(1, -(-fr.width() // mw), -(-fr.height() // mh))
            return fr.subsample(k) if k > 1 else fr
        except Exception:
            return None

    def all_inspo(self, limit=30):
        folder = self.inspo_folder()
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        ok = {".png", ".gif"} | ({".jpg", ".jpeg", ".webp", ".bmp"} if self.have_pil() else set())
        out = []
        for f in sorted(names, key=str.lower):
            if os.path.splitext(f)[1].lower() not in ok:
                continue
            path = os.path.join(folder, f)
            img = self.load_thumb(path)
            if img is None:
                continue
            lines = self.quote_lines(path, names, folder)
            out.append((img, random.choice(lines) if lines else None))
            if len(out) >= limit:
                break
        return out

    # ---- Parking Lot: ideas list (tab) + Alt+N quick capture ----
    def build_tabs(self, parent):
        bar = tk.Frame(parent, bg=FACE)
        bar.pack(fill="x", padx=8, pady=(4, 0))
        n = len(self.s.get("ideas", []))
        for key, label in (("main", "Checklist"), ("ideas", "Parking Lot (%d)" % n)):
            on = self.view == key
            lb = tk.Label(bar, text=label, font=FONT_B if on else FONT, bg=FACE if on else "#b4b4b4",
                          fg=TEXT if on else MUTED, relief="raised", bd=2, padx=12, pady=3 if on else 1,
                          cursor="hand2")
            lb.pack(side="left", padx=(0, 1), anchor="s")
            lb.bind("<Button-1>", lambda e, k=key: self.set_view(k))

    def set_view(self, k):
        self.view = k
        self.render()

    def tag_buttons(self, parent, var, cmd=None, with_all=False):
        """Win95 push-in toggle buttons: [All] [YouTube] [Editing] [Other]."""
        for name in (["All"] if with_all else []) + IDEA_TAGS:
            tk.Radiobutton(parent, text=name, variable=var, value=name, indicatoron=False, command=cmd,
                           font=("Tahoma", 8, "bold"), bg=FACE, activebackground=FACE, selectcolor=WARN,
                           relief="raised", bd=2, padx=8, pady=0, cursor="hand2").pack(side="left", padx=(0, 3))

    def add_idea(self, text, tag=None):
        text = (text or "").strip()
        if not text:
            return False
        self.s.setdefault("ideas", []).insert(0, {
            "id": "i%d" % int(time.time() * 1000), "text": text,
            "tag": tag or self.idea_tag_var.get(), "note": "", "added": time.time()})
        save(self.s)
        return True

    def add_idea_ui(self):
        e = self.new_idea
        if e is not None and self.add_idea(e.get()):
            self.render()
            self.root.after(60, self.refocus_idea_entry)

    def refocus_idea_entry(self):
        try:
            self.new_idea.focus_force()
        except (AttributeError, tk.TclError):
            pass

    def toggle_idea(self, it):
        self.idea_open = None if self.idea_open == it["id"] else it["id"]
        self.render()

    def delete_idea(self, it):
        self.s["ideas"] = [x for x in self.s.get("ideas", []) if x["id"] != it["id"]]
        self.idea_open = None
        save(self.s)
        self.render()

    def idea_to_quest(self, it, day_vars, at_entry):
        days = [i for i, v in enumerate(day_vars) if v.get()]
        raw = at_entry.get().strip()
        at = parse_time(raw) if raw else None
        if raw and not at:
            import tkinter.messagebox as mb
            mb.showwarning("MUSTDO.EXE", "I didn't understand that time.\nTry 14:00 or 2pm.", parent=self.win)
            return
        item = {"id": "s%d" % int(time.time() * 1000), "text": it["text"], "done": False, "added": time.time()}
        if days:
            item["days"] = days
        if at:
            item["at"] = at
        self.s["side"].append(item)
        it["quest"] = True
        save(self.s)
        self.render()

    def build_ideas(self, body):
        ideas = self.s.setdefault("ideas", [])
        tk.Label(body, text="PARKING LOT\nIdeas for later: videos, edits, anything. Press Alt+%s anywhere to save one fast."
                 % QUICK_IDEA_KEY, font=FONT, bg=FACE, justify="left", anchor="w", wraplength=420).pack(fill="x")
        ar = tk.Frame(body, bg=FACE)
        ar.pack(fill="x", pady=(8, 0))
        self.new_idea = self.entry(ar, 30)
        self.new_idea.pack(side="left")
        self.new_idea.bind("<Return>", lambda e: self.add_idea_ui())
        self.btn(ar, "Add idea", self.add_idea_ui, bold=True).pack(side="left", padx=(6, 0))
        tr = tk.Frame(body, bg=FACE)
        tr.pack(fill="x", pady=(4, 0))
        tk.Label(tr, text="Tag:", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
        self.tag_buttons(tr, self.idea_tag_var)
        fr = tk.Frame(body, bg=FACE)
        fr.pack(fill="x", pady=(10, 4))
        tk.Label(fr, text="Show:", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
        self.tag_buttons(fr, self.idea_filter_var, self.render, with_all=True)

        flt = self.idea_filter_var.get()
        shown = [i for i in ideas if flt == "All" or i.get("tag") == flt]
        lst = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
        lst.pack(fill="x")
        if not shown:
            msg = "Nothing here yet. Add your first idea!" if not ideas else "No ideas with this tag."
            tk.Label(lst, text=msg, bg=FIELD, fg=MUTED, font=FONT).pack(pady=10)
        for it in shown:
            self.build_idea_row(lst, it)

        br = tk.Frame(body, bg=FACE)
        br.pack(fill="x", pady=(10, 0))
        self.btn(br, "Back to checklist", lambda: self.set_view("main"), bold=True).pack(side="left", padx=(0, 6))
        if self.manual_open:
            self.btn(br, "Close", self.close_manual).pack(side="left")

    def build_idea_row(self, lst, it):
        row = tk.Frame(lst, bg=FIELD)
        row.pack(fill="x", padx=2, pady=2)
        top = tk.Frame(row, bg=FIELD)
        top.pack(fill="x")
        tag = it.get("tag", "Other")
        tk.Label(top, text=tag.upper(), font=("Tahoma", 7, "bold"), fg="#ffffff", bg=IDEA_COLORS.get(tag, "#606060"),
                 padx=4).pack(side="left", padx=(2, 6))
        opened = self.idea_open == it["id"]
        self.btn(top, "Close" if opened else ("Notes*" if it.get("note") else "Details"),
                 lambda it=it: self.toggle_idea(it)).pack(side="right", padx=2)
        if it.get("quest"):
            tk.Label(top, text="side quest", font=("Tahoma", 8, "italic"), fg=MUTED, bg=FIELD).pack(side="right", padx=4)
        tk.Label(top, text=it["text"], font=FONT, bg=FIELD, fg=TEXT, anchor="w", wraplength=240,
                 justify="left").pack(side="left", fill="x", expand=True)
        if opened:
            self.build_idea_panel(row, it)
        tk.Frame(lst, bg=LO, height=1).pack(fill="x")

    def build_idea_panel(self, row, it):
        p = tk.Frame(row, bg=FACE, bd=1, relief="sunken")
        p.pack(fill="x", padx=(24, 4), pady=4)
        tk.Label(p, text="Notes (hook, title, effect to try...):", font=("Tahoma", 8), bg=FACE,
                 anchor="w").pack(fill="x", padx=6, pady=(4, 0))
        txt = tk.Text(p, height=5, width=36, font=FONT, bg=FIELD, fg=TEXT, relief="sunken", bd=2,
                      wrap="word", undo=True)
        txt.pack(fill="x", padx=6, pady=2)
        txt.insert("1.0", it.get("note", ""))

        def save_note(e=None, it=it, txt=txt):
            try:
                it["note"] = txt.get("1.0", "end-1c")
            except tk.TclError:
                return
            save(self.s)
        txt.bind("<KeyRelease>", save_note)
        txt.bind("<FocusOut>", save_note)
        rb = tk.Frame(p, bg=FACE)
        rb.pack(fill="x", padx=6, pady=(0, 2))
        self.btn(rb, "Record with these notes", lambda: (save_note(), self.show_cue(it["id"])), bold=True).pack(side="left")
        tk.Label(rb, text="one line = one cue card", font=("Tahoma", 8), bg=FACE, fg=MUTED).pack(side="left", padx=6)

        tk.Label(p, text="Make it a side quest - only on these days (none = right away):", font=("Tahoma", 8),
                 bg=FACE, anchor="w").pack(fill="x", padx=6, pady=(6, 0))
        dr = tk.Frame(p, bg=FACE)
        dr.pack(fill="x", padx=6)
        dvars = []
        for d in DAYS:
            v = tk.IntVar(value=0)
            dvars.append(v)
            tk.Checkbutton(dr, text=d, variable=v, font=("Tahoma", 8), bg=FACE, activebackground=FACE).pack(side="left")
        ar = tk.Frame(p, bg=FACE)
        ar.pack(fill="x", padx=6, pady=(2, 6))
        tk.Label(ar, text="from", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 4))
        at = self.entry(ar, 6)
        at.pack(side="left")
        self.btn(ar, "Make side quest", lambda: self.idea_to_quest(it, dvars, at), bold=True).pack(side="left", padx=6)
        self.btn(ar, "Delete idea", lambda: self.delete_idea(it)).pack(side="right")

    def show_quick_idea(self):
        if self.idea_win is not None:
            try:
                self.idea_win.lift()
                self.idea_entry.focus_force()
                return
            except tk.TclError:
                self.idea_win = None
        self.idea_win = w = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Quick Idea", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        self.idea_hint = tk.Label(body, text="What's the idea?   (Enter = save, Esc = cancel)", font=FONT, bg=FACE,
                                  anchor="w")
        self.idea_hint.pack(fill="x")
        e = self.idea_entry = self.entry(body, 46)
        e.pack(fill="x", pady=(6, 6))
        e.bind("<Return>", lambda ev: self.save_quick_idea())
        e.bind("<Escape>", lambda ev: self.close_quick_idea())
        w.bind("<Escape>", lambda ev: self.close_quick_idea())
        tr = tk.Frame(body, bg=FACE)
        tr.pack(fill="x")
        self.tag_buttons(tr, self.idea_tag_var)
        br = tk.Frame(body, bg=FACE)
        br.pack(fill="x", pady=(8, 0))
        self.btn(br, "Save", self.save_quick_idea, bold=True).pack(side="left", padx=(0, 6))
        self.btn(br, "Cancel", self.close_quick_idea).pack(side="left")
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww, hh = max(w.winfo_reqwidth(), 420), w.winfo_reqheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, sh // 4))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        w.focus_force()
        e.focus_force()
        w.after(80, lambda: self._focus_quick())

    def _focus_quick(self):
        try:
            self.idea_entry.focus_force()
        except (AttributeError, tk.TclError):
            pass

    def save_quick_idea(self):
        try:
            text = self.idea_entry.get()
        except (AttributeError, tk.TclError):
            return
        if not self.add_idea(text):
            return
        try:
            self.idea_hint.config(text="Saved!  (%s)" % self.idea_tag_var.get(), fg="#006400", font=FONT_B)
            self.idea_entry.config(state="disabled")
            self.idea_win.after(650, self.close_quick_idea)
        except tk.TclError:
            self.close_quick_idea()
        if self.view == "ideas" and self.cur_mode == "overlay":
            self.render()

    def show_quick_side(self):
        if self.qs_win is not None:
            try:
                self.qs_win.lift()
                self.qs_entry.focus_force()
                return
            except tk.TclError:
                self.qs_win = None
        self.qs_win = w = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Quick Side Quest", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        self.qs_hint = tk.Label(body, text="New side quest?   (Enter = add, Esc = cancel)", font=FONT, bg=FACE,
                                anchor="w")
        self.qs_hint.pack(fill="x")
        e = self.qs_entry = self.entry(body, 46)
        e.pack(fill="x", pady=(6, 6))
        e.bind("<Return>", lambda ev: self.save_quick_side())
        e.bind("<Escape>", lambda ev: self.close_quick_side())
        w.bind("<Escape>", lambda ev: self.close_quick_side())
        tk.Label(body, text="(Want it on a certain day / time? Set that in Edit mode.)", font=("Tahoma", 8),
                 bg=FACE, fg=MUTED, anchor="w").pack(fill="x")
        br = tk.Frame(body, bg=FACE)
        br.pack(fill="x", pady=(8, 0))
        self.btn(br, "Add", self.save_quick_side, bold=True).pack(side="left", padx=(0, 6))
        self.btn(br, "Cancel", self.close_quick_side).pack(side="left")
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww, hh = max(w.winfo_reqwidth(), 420), w.winfo_reqheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, sh // 4))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        w.focus_force()
        e.focus_force()
        w.after(80, lambda: self.qs_entry.focus_force() if self.qs_entry is not None else None)

    def save_quick_side(self):
        try:
            name = self.qs_entry.get().strip()
        except (AttributeError, tk.TclError):
            return
        if not name:
            return
        self.s["side"].append({"id": "s%d" % int(time.time() * 1000), "text": name, "done": False,
                               "added": time.time()})
        save(self.s)
        try:
            self.qs_hint.config(text="Added!", fg="#006400", font=FONT_B)
            self.qs_entry.config(state="disabled")
            self.qs_win.after(650, self.close_quick_side)
        except tk.TclError:
            self.close_quick_side()
        self.render()

    def close_quick_side(self):
        try:
            if self.qs_win is not None:
                self.qs_win.destroy()
        except tk.TclError:
            pass
        self.qs_win = None
        self.qs_entry = None

    def close_quick_idea(self):
        try:
            if self.idea_win is not None:
                self.idea_win.destroy()
        except tk.TclError:
            pass
        self.idea_win = None
        self.idea_entry = None

    # ---- Cue cards: your notes, one point at a time, for when you're recording ----
    def cue_points(self, it):
        """One line of the idea's notes = one cue card (bullets / numbers are stripped)."""
        pts = []
        for ln in (it.get("note") or "").splitlines():
            ln = re.sub(r"^\s*(?:[-*\u2022]+|\d+[.)])\s*", "", ln).strip()
            if ln:
                pts.append(ln)
        return pts or [it["text"]]

    def hide_from_capture(self, w):
        """Windows 10 (2004+) / 11: make this window invisible to screen capture (OBS display / region capture)."""
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p
            u.GetParent.argtypes = [ctypes.c_void_p]
            u.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            w.update_idletasks()
            i = w.winfo_id()
            ok = False
            for h in {u.GetParent(i) or i, i}:
                if u.SetWindowDisplayAffinity(h, 0x11):          # WDA_EXCLUDEFROMCAPTURE
                    ok = True
            return ok
        except Exception:
            return False

    def idea_label(self, it):
        label = "[%s] %s" % (it.get("tag", "Other"), it["text"])
        return label if len(label) <= 58 else label[:55] + "..."

    def show_cue(self, idea_id=None):
        ideas = self.s.get("ideas", [])
        if idea_id:
            self.cue_idea_id, self.cue_i = idea_id, 0
        elif self.cue_idea_id not in {i["id"] for i in ideas}:
            self.cue_idea_id, self.cue_i = (ideas[0]["id"] if ideas else None), 0
        if self.cue_win is not None:
            try:
                self.refresh_cue()
                self.cue_win.lift()
                return
            except tk.TclError:
                self.cue_win = None
        cfg = self.s.setdefault("cue", {})
        self.cue_win = w = self.make_window()
        if HIDE_LIST_WHILE_RECORDING and not self.float_hidden:
            self.cue_hid_float = True
            self.float_hidden = True
            self.update_float()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Cue Cards", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=10, pady=8)

        top = tk.Frame(body, bg=FACE)
        top.pack(fill="x")
        self.cue_pick = tk.StringVar(master=self.root, value="-")
        self.cue_menu = tk.OptionMenu(top, self.cue_pick, "-")
        self.cue_menu.config(font=FONT, bg=FACE, activebackground=FACE, relief="raised", bd=2,
                             highlightthickness=0, anchor="w", width=46)
        self.cue_menu.pack(side="left", fill="x", expand=True)
        self.cue_count = tk.Label(top, text="", font=FONT_B, bg=FACE)
        self.cue_count.pack(side="right", padx=(8, 0))

        card = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
        card.pack(fill="x", pady=(8, 4))
        self.cue_now = tk.Label(card, text="", font=("Tahoma", cfg.get("size", 22), "bold"), bg=FIELD, fg=TEXT,
                                wraplength=560, justify="center", height=3)
        # list view: ALL your lines at once, the current one highlighted
        self.cue_listf = tk.Frame(card, bg=FIELD)
        sb = tk.Scrollbar(self.cue_listf)
        sb.pack(side="right", fill="y")
        self.cue_list = tk.Text(self.cue_listf, width=44, height=6, wrap="word", bg=FIELD, fg=TEXT, relief="flat",
                                bd=0, padx=8, pady=6, cursor="arrow", yscrollcommand=sb.set, takefocus=0,
                                spacing1=2, spacing3=2)
        sb.config(command=self.cue_list.yview)
        self.cue_list.pack(side="left", fill="both", expand=True)
        self.cue_list.bind("<Button-1>", self.cue_click)
        self.cue_next = tk.Label(body, text="", font=("Tahoma", 11), bg=FACE, fg=MUTED, wraplength=560,
                                 justify="left", anchor="w", height=2)
        self.cue_fonts()

        row = tk.Frame(body, bg=FACE)
        row.pack(fill="x", pady=(4, 0))
        self.btn(row, "< Back", lambda: self.cue_step(-1)).pack(side="left", padx=(0, 4))
        self.btn(row, "Next >", lambda: self.cue_step(1), bold=True).pack(side="left", padx=(0, 10))
        self.cue_modebtn = self.btn(row, "Show cards", self.cue_mode)
        self.cue_modebtn.pack(side="left")
        self.btn(row, "Close", self.close_cue).pack(side="right")
        row2 = tk.Frame(body, bg=FACE)
        row2.pack(fill="x", pady=(4, 0))
        tk.Label(row2, text="Text", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 2))
        self.btn(row2, "A-", lambda: self.cue_size(-1)).pack(side="left", padx=1)
        self.btn(row2, "A+", lambda: self.cue_size(1)).pack(side="left", padx=(1, 14))
        tk.Label(row2, text="Opacity", font=("Tahoma", 8), bg=FACE).pack(side="left", padx=(0, 2))
        self.btn(row2, "-", lambda: self.cue_alpha(-1)).pack(side="left", padx=1)
        self.btn(row2, "+", lambda: self.cue_alpha(1)).pack(side="left", padx=1)
        self.cue_status = tk.Label(body, text="", font=("Tahoma", 8), bg=FACE, fg=MUTED, anchor="w")
        self.cue_status.pack(fill="x", pady=(6, 0))

        for key in ("<Right>", "<Down>", "<space>"):
            w.bind(key, lambda e: self.cue_step(1))
        for key in ("<Left>", "<Up>"):
            w.bind(key, lambda e: self.cue_step(-1))
        w.bind("<Escape>", lambda e: self.close_cue())
        w.attributes("-alpha", cfg.get("alpha", 0.85))
        self.apply_cue_mode()
        self.refresh_cue()
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        ww, hh = w.winfo_reqwidth(), w.winfo_reqheight()
        x = min(max(0, cfg.get("x", (sw - ww) // 2)), max(0, sw - ww))
        y = min(max(0, cfg.get("y", 20)), max(0, sh - hh))
        w.geometry("+%d+%d" % (x, y))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        hidden = self.hide_from_capture(w)
        self.cue_status.config(
            text=("Hidden from screen recording: ON   |   Alt+PgDn next, Alt+PgUp back, Alt+R hide" if hidden
                  else "Could not hide from recording (needs Windows 10 2004+ / 11)   |   Alt+R show/hide"),
            fg=MUTED if hidden else "#a00000")

    def cue_fonts(self):
        size = self.s.setdefault("cue", {}).get("size", 22)
        ls = max(10, size - 4)
        self.cue_now.config(font=("Tahoma", size, "bold"))
        self.cue_list.config(font=("Tahoma", ls))
        self.cue_list.tag_configure("cur", font=("Tahoma", ls, "bold"), background=WARN)
        self.cue_next.config(font=("Tahoma", max(10, ls - 6)))

    def apply_cue_mode(self):
        cards = self.s.setdefault("cue", {}).get("mode", "list") == "cards"
        self.cue_now.pack_forget()
        self.cue_listf.pack_forget()
        self.cue_next.pack_forget()
        if cards:
            self.cue_now.pack(fill="x", padx=10, pady=10)
            self.cue_next.pack(fill="x", after=self.cue_now.master)
        else:
            self.cue_listf.pack(fill="both", expand=True, padx=2, pady=2)
        self.cue_modebtn.config(text="Show list" if cards else "Show cards")

    def cue_mode(self):
        cfg = self.s.setdefault("cue", {})
        cfg["mode"] = "list" if cfg.get("mode", "list") == "cards" else "cards"
        save(self.s)
        self.apply_cue_mode()
        self.refresh_cue()

    def cue_click(self, e):
        """Click a line in the list to move the highlight there."""
        try:
            line = int(self.cue_list.index("@%d,%d" % (e.x, e.y)).split(".")[0]) - 1
        except (ValueError, tk.TclError):
            return "break"
        self.cue_i = max(0, line)
        self.refresh_cue()
        return "break"

    def refresh_cue(self):
        ideas = self.s.get("ideas", [])
        menu = self.cue_menu["menu"]
        menu.delete(0, "end")
        cur = None
        for it in ideas:
            menu.add_command(label=self.idea_label(it), command=lambda i=it["id"]: self.cue_select(i))
            if it["id"] == self.cue_idea_id:
                cur = it
        cards = self.s.setdefault("cue", {}).get("mode", "list") == "cards"
        lst = self.cue_list
        lst.config(state="normal")
        lst.delete("1.0", "end")
        if cur is None:
            self.cue_pick.set("(no ideas yet)")
            msg = "Add ideas in the Parking Lot (Alt+N), then write your reminders in Details."
            self.cue_now.config(text=msg)
            lst.insert("1.0", msg)
            lst.config(state="disabled")
            self.cue_count.config(text="")
            self.cue_next.config(text="")
            return
        self.cue_pick.set(self.idea_label(cur))
        pts = self.cue_points(cur)
        self.cue_i = max(0, min(self.cue_i, len(pts) - 1))
        # list view
        for k, pt in enumerate(pts):
            lst.insert("end", "\u2022 " + pt + ("\n" if k < len(pts) - 1 else ""), "cur" if k == self.cue_i else "")
        lst.config(height=max(3, min(len(pts) + sum(len(x) // 44 for x in pts), 12)), state="disabled")
        lst.see("%d.0" % (self.cue_i + 1))
        # cards view
        self.cue_now.config(text=pts[self.cue_i])
        self.cue_count.config(text="%d / %d" % (self.cue_i + 1, len(pts)))
        if not cur.get("note"):
            nxt = "No notes yet - add them in Parking Lot > Details (one line each)."
        elif self.cue_i + 1 < len(pts):
            nxt = "Next:  " + pts[self.cue_i + 1]
        else:
            nxt = "(that was the last one)"
        self.cue_next.config(text=nxt)

    def cue_select(self, idea_id):
        self.cue_idea_id, self.cue_i = idea_id, 0
        self.refresh_cue()

    def cue_step(self, d):
        if self.cue_win is None:
            return
        self.cue_i += d
        try:
            self.refresh_cue()
        except tk.TclError:
            self.cue_win = None

    def cue_size(self, d):
        cfg = self.s.setdefault("cue", {})
        cfg["size"] = max(12, min(48, cfg.get("size", 22) + 2 * d))
        try:
            self.cue_fonts()
        except tk.TclError:
            return
        save(self.s)

    def cue_alpha(self, d):
        cfg = self.s.setdefault("cue", {})
        cfg["alpha"] = max(0.3, min(1.0, round(cfg.get("alpha", 0.85) + 0.1 * d, 2)))
        try:
            self.cue_win.attributes("-alpha", cfg["alpha"])
        except (AttributeError, tk.TclError):
            return
        save(self.s)

    def close_cue(self):
        try:
            if self.cue_win is not None:
                cfg = self.s.setdefault("cue", {})
                cfg["x"], cfg["y"] = self.cue_win.winfo_x(), self.cue_win.winfo_y()
                save(self.s)
                self.cue_win.destroy()
        except tk.TclError:
            pass
        self.cue_win = None
        if self.cue_hid_float:
            self.cue_hid_float = False
            self.float_hidden = False
            self.update_float()

    def cue_command(self, cmd):
        if cmd == "cue_toggle":
            if self.cue_win is not None:
                self.close_cue()
            else:
                self.show_cue()
        elif self.cue_win is not None:
            self.cue_step(1 if cmd == "cue_next" else -1)

    # ---- "good morning" window (once per day) ----
    def show_morning(self):
        self.s["morning"] = today()
        save(self.s)
        self.morning_imgs = []
        self.morning_win = w = self.make_window()
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - New Day!", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)

        hr = dt.datetime.now().hour
        greet = "GOOD MORNING!" if hr < 12 else ("GOOD AFTERNOON!" if hr < 18 else "GOOD EVENING!")
        cv = tk.Canvas(body, width=520, height=90, bg="#34b4f5", highlightthickness=0, bd=2, relief="sunken")
        cv.pack()
        cv.create_text(263, 35, text=greet, font=("Courier New", 26, "bold"), fill="#000080")
        cv.create_text(260, 32, text=greet, font=("Courier New", 26, "bold"), fill="#ffffff")
        cv.create_text(260, 68, text="Let's start the day!", font=("Courier New", 15, "bold"), fill="#000080")

        n = len(self.active_tasks())
        tk.Label(body, text="%d thing(s) on your list today. Remember why you're doing this:" % n,
                 font=FONT_B, bg=FACE).pack(pady=(10, 6))

        bottom = tk.Frame(body, bg=FACE)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        tk.Button(bottom, text="LET'S GO!!   LET'S GO!!", command=self.close_morning, font=("Tahoma", 14, "bold"),
                  bg=FACE, activebackground=FACE, relief="raised", bd=3, padx=16, pady=4,
                  cursor="hand2").pack()

        area = ScrollArea(body, FIELD)
        area.pack(side="top", fill="both", expand=True)
        inner = area.inner
        items = self.all_inspo()
        if items:
            for k, (img, quote) in enumerate(items):
                self.morning_imgs.append(img)
                cell = tk.Frame(inner, bg=FIELD, bd=2, relief="sunken")
                cell.grid(row=k // 2, column=k % 2, padx=6, pady=6, sticky="n")
                tk.Label(cell, image=img, bg=FIELD).pack(padx=4, pady=4)
                if quote:
                    tk.Label(cell, text=quote, font=("Tahoma", 9, "bold"), bg=FIELD, fg="#000080",
                             wraplength=230, justify="center").pack(padx=4, pady=(0, 6))
            inner.grid_columnconfigure(0, weight=1)
            inner.grid_columnconfigure(1, weight=1)
        else:
            for q in DEFAULT_QUOTES:
                tk.Label(inner, text=q, font=("Tahoma", 10, "bold"), bg=FIELD, fg="#000080",
                         wraplength=480, justify="center").pack(pady=6, padx=8)
            tk.Label(inner, text="(Put pictures + same-name .txt files in the 'inspo' folder next to mustdoV9.pyw)",
                     font=("Tahoma", 8), bg=FIELD, fg=MUTED, wraplength=480).pack(pady=6)

        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        area.canvas.config(height=max(100, min(inner.winfo_reqheight(), sh - 360)))
        w.update_idletasks()
        ww, hh = max(w.winfo_reqwidth(), 560), min(w.winfo_reqheight(), sh - 40)
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, max(10, (sh - hh) // 2)))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def close_morning(self):
        try:
            if self.morning_win is not None:
                self.morning_win.destroy()
        except tk.TclError:
            pass
        self.morning_win = None
        self.morning_imgs = []

    def animate(self, lb, frames, delays, i, token):
        if token != self.nag_anim_token:
            return
        try:
            lb.config(image=frames[i])
        except tk.TclError:
            return
        self.nag_anim = self.root.after(delays[i], lambda: self.animate(lb, frames, delays, (i + 1) % len(frames), token))

    def spam_click_nag(self, event):
        if getattr(self, "nag_btn_locked", False):
            import tkinter.messagebox as mb
            msg = random.choice(GUILT_TRIPS)
            mb.showerror("MUSTDO.EXE", msg, parent=self.nag)

    def show_nag(self, name, kind="work"):
        if self.nag_open and self.nag is not None:
            if kind == "manual" and self.nag_kind == "manual":
                # pressed Inspo again: swap the old popup for a fresh picture (keeps any snooze timer)
                keep = self.nag_quiet_until
                self.close_nag(0)
                self.nag_quiet_until = keep
            else:
                # some other popup is already up: just bring it forward, never stack a second one
                try:
                    self.nag.lift()
                except tk.TclError:
                    pass
                return
        self.nag_open = True
        self.nag_kind = kind
        self.nag_lbl = self.nag_fn = None
        self.nag_btn_locked = False
        self.nag_anim_token = getattr(self, "nag_anim_token", 0) + 1
        self.nag = w = self.make_window()
        
        # Bind the click event to the whole window to catch impatient clicks
        w.bind("<Button-1>", self.spam_click_nag)
        
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Hey!" if kind == "work" else "MUSTDO.EXE - Focus!", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        
        # Unbind frame specifically so we don't double trigger, just let it bubble or bind explicitly
        for child in (outer, body):
            child.bind("<Button-1>", self.spam_click_nag)

        if kind == "work":
            left = [t["text"] for t in self.active_tasks() if not t["done"]]
            more = "  +%d more" % (len(left) - 3) if len(left) > 3 else ""
            tk.Label(body, text="You're on %s.\nAre you doing your work right now?" % name, font=FONT_BIG,
                     bg=FACE, justify="left").pack(anchor="w")
            tk.Label(body, text="Still to do: " + ", ".join(left[:3]) + more, font=("Tahoma", 9), fg=MUTED,
                     bg=FACE, wraplength=360, justify="left").pack(anchor="w", pady=(6, 8))
        else:
            got, quote = self.pick_inspo()
            width = INSPO_MAX[0]
            if got:
                frames, delays = got
                self.nag_imgs = frames
                width = max(frames[0].width(), 360)
                lb = tk.Label(body, image=frames[0], bg=FACE, bd=2, relief="sunken")
                lb.pack(pady=(0, 8))
                lb.bind("<Button-1>", self.spam_click_nag)
                if len(frames) > 1:
                    self.animate(lb, frames, delays, 0, self.nag_anim_token)
            tk.Label(body, text=quote, font=("Tahoma", 12, "bold"), bg=FACE, fg="#000080",
                     wraplength=width, justify="center").pack(pady=(0, 6))
            
            run = self.side_running()
            if kind == "manual":
                tk.Label(body, text="Here is your inspiration!", font=("Tahoma", 9), fg=MUTED, bg=FACE).pack()
            elif run:
                tk.Label(body, text="You're on %s - you said you'd work on:" % name, font=("Tahoma", 9), fg=MUTED, bg=FACE).pack()
                t = run[0]
                self.nag_lbl = tk.Label(body, font=FONT_B, bg=FACE, wraplength=width)
                self.nag_lbl.pack(pady=(0, 8))
                self.nag_fn = lambda t=t: self.work_text(t)
                self.nag_lbl.config(text=self.nag_fn())
            else:
                tk.Label(body, text="You have idle side quests pending!", font=("Tahoma", 9), fg=MUTED, bg=FACE).pack()

        r = tk.Frame(body, bg=FACE)
        r.pack()
        r.bind("<Button-1>", self.spam_click_nag)
        
        back_btn = self.btn(r, "Back to work", lambda: self.close_nag(DISTRACT_COOLDOWN_MIN), bold=True)
        back_btn.pack(side="left", padx=(0, 6))
        
        break_btn = self.btn(r, "Taking a break (%d min)" % DISTRACT_BREAK_MIN, lambda: self.close_nag(DISTRACT_BREAK_MIN))
        break_btn.pack(side="left")
        
        # The 10-Second Trap Logic
        if kind in ("inspo", "auto"):
            self.nag_btn_locked = True
            self.nag_trap_time = 10
            back_btn.config(state="disabled")
            break_btn.config(state="disabled")
            
            def update_trap():
                if not self.nag_open: return
                if self.nag_trap_time > 0:
                    back_btn.config(text="Wait %ds..." % self.nag_trap_time)
                    self.nag_trap_time -= 1
                    self.root.after(1000, update_trap)
                else:
                    self.nag_btn_locked = False
                    back_btn.config(text="Back to work", state="normal")
                    break_btn.config(state="normal")
            
            update_trap()
            
            # Re-bind click on the buttons so it intercepts when disabled
            back_btn.bind("<Button-1>", self.spam_click_nag)
            break_btn.bind("<Button-1>", self.spam_click_nag)

        w.update_idletasks()
        ww, hh = max(w.winfo_reqwidth(), 400), w.winfo_reqheight()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, max(10, (sh - hh) // 2)))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)
        self.notify()

    def close_nag(self, quiet_minutes):
        self.nag_quiet_until = time.time() + quiet_minutes * 60
        self.nag_open = False
        self.nag_anim_token = getattr(self, "nag_anim_token", 0) + 1
        try:
            if self.nag_anim:
                self.root.after_cancel(self.nag_anim)
        except Exception:
            pass
        self.nag_anim = None
        self.nag_lbl = self.nag_fn = None
        self.nag_imgs = []
        try:
            if self.nag is not None:
                self.nag.destroy()
        except tk.TclError:
            pass
        self.nag = None

    def build_congrats(self, body):
        cv = tk.Canvas(body, width=420, height=120, bg="#34b4f5", highlightthickness=0, bd=0, relief="sunken")
        cv.pack()
        cv.create_text(213, 63, text="ALL DONE!", font=("Courier New", 34, "bold"), fill="#000080")
        cv.create_text(210, 60, text="ALL DONE!", font=("Courier New", 34, "bold"), fill="#ffffff")
        self.congrats_canvas = cv
        tk.Label(body, text="You've done everything for today!\nSee you tomorrow!", font=("Tahoma", 13, "bold"),
                 bg=FACE, justify="center").pack(pady=(12, 4))
        tk.Label(body, text="Streak: %d day(s)   Best: %d" % (self.cur_streak(), self.s["best"]), font=FONT,
                 bg=FACE, fg=MUTED).pack()
        self.btn(body, "See you tomorrow!", self.dismiss_congrats, bold=True).pack(pady=(10, 2))

    def build_sched(self, body):
        s = self.s
        lead = tk.Frame(body, bg=FACE)
        lead.pack(fill="x")
        tk.Label(lead, text="Class schedule\nThe checklist hides itself during these times every week.",
                 font=FONT, bg=FACE, justify="left").pack(anchor="w")
        lst = tk.Frame(body, bg=FIELD, relief="sunken", bd=2)
        lst.pack(fill="x", pady=8)
        if not s["schedule"]:
            tk.Label(lst, text="No classes yet.", bg=FIELD, fg=MUTED, font=FONT).pack(pady=10)
        for i, e in enumerate(s["schedule"]):
            r = tk.Frame(lst, bg=FIELD)
            r.pack(fill="x", padx=4, pady=3)
            days = ", ".join(DAYS[d] for d in sorted(e["days"]))
            tk.Label(r, text="%s\n%s  %s-%s" % (e.get("name") or "Class", days, e["start"], e["end"]),
                     font=FONT, bg=FIELD, justify="left", anchor="w").pack(side="left")
            self.btn(r, "Delete", lambda i=i: self.del_sched(i)).pack(side="right")
        g = tk.LabelFrame(body, text=" Add a class ", font=FONT, bg=FACE, padx=8, pady=6)
        g.pack(fill="x")
        dr = tk.Frame(g, bg=FACE)
        dr.pack(fill="x")
        self.day_vars = []
        for i, d in enumerate(DAYS):
            v = tk.IntVar(value=0)
            self.day_vars.append(v)
            tk.Checkbutton(dr, text=d, variable=v, font=("Tahoma", 9), bg=FACE, activebackground=FACE).pack(side="left")
        tr = tk.Frame(g, bg=FACE)
        tr.pack(fill="x", pady=4)
        tk.Label(tr, text="From", font=FONT, bg=FACE).pack(side="left")
        self.s_start = self.entry(tr, 6)
        self.s_start.insert(0, "09:00")
        self.s_start.pack(side="left", padx=4)
        tk.Label(tr, text="to", font=FONT, bg=FACE).pack(side="left")
        self.s_end = self.entry(tr, 6)
        self.s_end.insert(0, "10:30")
        self.s_end.pack(side="left", padx=4)
        tk.Label(tr, text="(24h HH:MM)", font=("Tahoma", 8), bg=FACE).pack(side="left")
        nr = tk.Frame(g, bg=FACE)
        nr.pack(fill="x")
        tk.Label(nr, text="Name", font=FONT, bg=FACE).pack(side="left")
        self.s_name = self.entry(nr, 24)
        self.s_name.pack(side="left", padx=4)
        br = tk.Frame(body, bg=FACE)
        br.pack(fill="x", pady=(8, 0))
        self.btn(br, "Add class", self.add_sched, bold=True).pack(side="left", padx=(0, 6))
        self.btn(br, "Back", self.back_main).pack(side="left")

    def show_pill(self, m):
        p, s, now = self.pill, self.s, time.time()
        for c in p.winfo_children():
            c.destroy()
        if m == "class" and self.class_info():
            self.show_chip()
            return
        f = tk.Frame(p, bg=FACE, bd=2, relief="raised")
        f.pack()
        row = tk.Frame(f, bg=FACE)
        row.pack(padx=8, pady=6)

        def add_label(fn):
            lb = tk.Label(row, font=FONT_B, bg=FACE, text=fn())
            lb.pack(side="left", padx=(0, 8))
            self.dyn.append((lb, fn))
            return lb

        if m == "class":
            ci = self.class_info()
            add_label(lambda: "%s - back at %s (%s)" % (ci["name"], clock(ci["until"]), fmt(ci["until"] - time.time())))
            self.btn(row, "End early", self.end_class).pack(side="left")
        elif m == "skip":
            add_label(lambda: "Snoozed - back in " + fmt(s["skipUntil"] - time.time()))
            self.btn(row, "Back now", self.unskip).pack(side="left")
        elif m == "done":
            add_label(lambda: "All done! Streak: %d day(s)" % self.cur_streak())
            self.btn(row, "Edit list", self.toggle_edit).pack(side="left", padx=(0, 6))
            self.btn(row, "Reset", self.reset_all).pack(side="left")
        else:  # working
            t = self.running()[0]
            wl = add_label(lambda: "Working: " + self.work_text(t))
            wl.bind("<Double-Button-1>", lambda e, t=t: self.ask_label(
                t.get("label") or t["text"], lambda lab, t=t: self.set_label(t, lab),
                "MUSTDO.EXE - Change what you're doing"))
            self.btn(row, "Done early", lambda: self.mark_done(t)).pack(side="left", padx=(0, 6))
            self.btn(row, "Open list", self.open_peek).pack(side="left")
        p.update_idletasks()
        w, h = p.winfo_reqwidth(), p.winfo_reqheight()
        sw, sh = p.winfo_screenwidth(), p.winfo_screenheight()
        x, y = self.s.get("pillPos") or (sw - w - 14, sh - h - 70)
        p.geometry("+%d+%d" % (max(0, min(x, sw - w)), max(0, min(y, sh - h))))
        self.pill_drag(f, row)
        self.pill_finish()

    def pill_finish(self):
        p = self.pill
        p.deiconify()
        p.lift()
        p.attributes("-topmost", True)
        if not getattr(self, "_pill_bound", False):
            self._pill_bound = True
            p.bind("<Enter>", lambda e: self.pill_fade())
            p.bind("<Leave>", lambda e: self.pill_fade())
        self.pill_fade()

    def show_chip(self):
        """Tiny timer shown during class. Drag to move (remembered); click for the 'class ended?' popup."""
        p, ci = self.pill, self.class_info()
        f = tk.Frame(p, bg=FACE, bd=2, relief="raised", cursor="hand2")
        f.pack()
        fn = lambda: "%s %s" % ((ci["name"] or "Class")[:14], fmt(ci["until"] - time.time()))
        lb = tk.Label(f, text=fn(), font=FONT_B, bg=FACE, padx=6, pady=1, cursor="hand2")
        lb.pack()
        self.dyn.append((lb, fn))
        drag = {}

        def clamp(x, y):
            return (max(0, min(x, p.winfo_screenwidth() - p.winfo_width())),
                    max(0, min(y, p.winfo_screenheight() - p.winfo_height())))

        def press(e):
            drag.update(x=e.x_root, y=e.y_root, px=p.winfo_x(), py=p.winfo_y(), moved=False)

        def move(e):
            if not drag:
                return
            dx, dy = e.x_root - drag["x"], e.y_root - drag["y"]
            if abs(dx) + abs(dy) > 4:
                drag["moved"] = True
            if drag["moved"]:
                p.geometry("+%d+%d" % clamp(drag["px"] + dx, drag["py"] + dy))

        def release(e):
            if not drag:
                return
            if drag["moved"]:
                self.s["chipPos"] = [p.winfo_x(), p.winfo_y()]
                save(self.s)
            else:
                self.open_class_popup()
            drag.clear()
        for wd in (f, lb):
            wd.bind("<ButtonPress-1>", press)
            wd.bind("<B1-Motion>", move)
            wd.bind("<ButtonRelease-1>", release)
        p.update_idletasks()
        x, y = self.s.get("chipPos") or CHIP_DEFAULT_POS
        w, h = p.winfo_reqwidth(), p.winfo_reqheight()
        x, y = max(0, min(x, p.winfo_screenwidth() - w)), max(0, min(y, p.winfo_screenheight() - h))
        p.geometry("+%d+%d" % (x, y))
        self.pill_finish()

    def open_class_popup(self):
        ci = self.class_info()
        if self.class_pop is not None or not ci:
            return
        w = self.make_window()
        self.class_pop = w
        outer = tk.Frame(w, bg=FACE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)
        self.title_bar(outer, "MUSTDO.EXE - Class", draggable_window=w)
        body = tk.Frame(outer, bg=FACE)
        body.pack(fill="both", expand=True, padx=14, pady=10)
        self.class_fn = lambda: "%s ends at %s  (%s left)" % (ci["name"] or "Class", clock(ci["until"]),
                                                          fmt(ci["until"] - time.time()))
        self.class_lbl = tk.Label(body, text=self.class_fn(), font=FONT_BIG, bg=FACE, justify="left")
        self.class_lbl.pack(anchor="w", pady=(0, 10))
        r = tk.Frame(body, bg=FACE)
        r.pack(anchor="w")
        self.btn(r, "Class ended - end now", self.end_class, bold=True).pack(side="left", padx=(0, 6))
        self.btn(r, "Keep going", self.close_class_pop).pack(side="left")
        w.update_idletasks()
        ww, hh = max(w.winfo_reqwidth(), 380), w.winfo_reqheight()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry("%dx%d+%d+%d" % (ww, hh, (sw - ww) // 2, max(10, (sh - hh) // 2)))
        w.deiconify()
        w.lift()
        w.attributes("-topmost", True)

    def close_class_pop(self):
        w, self.class_pop = self.class_pop, None
        self.class_lbl = self.class_fn = None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def pill_fade(self):
        """Solid while the mouse is over the bar, see-through otherwise."""
        p = self.pill
        try:
            x, y = p.winfo_pointerxy()
            inside = p.winfo_rootx() <= x < p.winfo_rootx() + p.winfo_width() and \
                p.winfo_rooty() <= y < p.winfo_rooty() + p.winfo_height()
            p.attributes("-alpha", 1.0 if inside else PILL_OPACITY)
        except tk.TclError:
            pass

    # ---- actions ----
    def changed(self):
        self.check_complete()
        now_done = self.all_done()
        if now_done and not self.was_done:
            self.celebrate()
        self.was_done = now_done
        save(self.s)
        self.render()

    def find(self, t):
        return t

    def toggle(self, t):
        t["done"] = not t["done"]
        if t["done"]:
            self.session_end(t, "done")
            t["endAt"] = None
        self.changed()

    def start_timer(self, t):
        if ASK_LABEL_ON_START:
            self.ask_label(t["text"], lambda lab, t=t: self._start_timer(t, lab))
        else:
            self._start_timer(t, None)

    def _start_timer(self, t, label):
        t["endAt"] = time.time() + t["mins"] * 60
        self.session_begin(t, label)
        self.alerted.discard(t["id"])
        self.peek = False
        self.changed()

    def stop_timer(self, t):
        self.session_end(t, "cancelled")
        t["endAt"] = None
        self.changed()

    def mark_done(self, t):
        self.session_end(t, "done")
        t["done"], t["endAt"] = True, None
        self.peek = False
        self.changed()

    def more_time(self, t):
        t["endAt"] = time.time() + EXTRA_MINUTES * 60
        self.alerted.discard(t["id"])
        self.peek = False
        self.changed()

    def delete(self, t):
        self.s["tasks"].remove(t)
        self.changed()

    def add_task(self):
        name = self.new_text.get().strip()
        try:
            mins = int(self.new_mins.get().strip())
        except ValueError:
            mins = None
        days = getattr(self, "task_day_vars", None)
        d_list = [i for i, v in enumerate(days) if v.get()] if days else list(range(7))
        if not d_list: d_list = list(range(7))
        if name:
            self.s["tasks"].append({"id": "t%d" % int(time.time() * 1000), "text": name,
                                    "mins": mins if mins and mins > 0 else None, "done": False, "endAt": None, "days": d_list})
        self.changed()

    def toggle_edit(self):
        self.editing = not self.editing
        if not self.editing and self.manual_open and self.auto_close_edit:
            self.manual_open = self.auto_close_edit = False
            self.float_hidden = False
        self.changed()

    def close_manual(self):
        self.float_hidden = False   # side quests float again
        self.manual_open = self.auto_close_edit = self.editing = False
        self.view = "main"
        self.changed()

    def dismiss_congrats(self):
        self.congrats_until = 0
        self.stop_confetti()
        self.changed()

    def toggle_class_panel(self):
        self.show_class_panel = not self.show_class_panel
        self.render()

    def start_class(self, hours):
        self.s["classUntil"] = time.time() + hours * 3600
        self.show_class_panel = False
        self.changed()

    def start_custom_class(self):
        try:
            h = float(self.class_hours.get().strip())
        except ValueError:
            return
        if h > 0:
            self.start_class(h)

    def end_class(self):
        self.close_class_pop()
        ci = self.class_info()
        self.s["classUntil"] = None
        if ci and not ci.get("manual"):  # ending a scheduled class early: ignore it until its end time
            self.s["schedOff"] = ci["until"]
        self.changed()

    def skip(self):
        if self.s["skipsUsed"] < MAX_SKIPS:
            self.s["skipsUsed"] += 1
            self.s["skipUntil"] = time.time() + SKIP_MINUTES * 60
            self.changed()

    def unskip(self):
        self.s["skipUntil"] = None
        self.changed()

    def open_peek(self):
        self.peek = True
        self.render()

    def hide_peek(self):
        self.peek = False
        self.render()

    def reset_all(self):
        for t in self.active_tasks():
            t["done"], t["endAt"], t["startedAt"] = False, None, None
        self.changed()

    def open_sched(self):
        self.view = "schedule"
        self.render()

    def back_main(self):
        self.view = "main"
        self.render()

    def del_sched(self, i):
        del self.s["schedule"][i]
        self.changed()

    def add_sched(self):
        days = [i for i, v in enumerate(self.day_vars) if v.get()]
        a, b = self.s_start.get().strip(), self.s_end.get().strip()
        ok = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")
        if not (days and ok.match(a) and ok.match(b)):
            return
        a, b = "%02d:%s" % (int(a.split(":")[0]), a.split(":")[1]), "%02d:%s" % (int(b.split(":")[0]), b.split(":")[1])
        if to_min(b) <= to_min(a):
            return
        self.s["schedule"].append({"days": days, "start": a, "end": b, "name": self.s_name.get().strip()})
        self.changed()

    # ---- confetti ----
    def start_confetti(self, fallback=None):
        self.stop_confetti()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        top = cv = None
        try:  # full-screen see-through window (Windows)
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            top.configure(bg=TRANSP)
            top.attributes("-topmost", True)
            top.attributes("-transparentcolor", TRANSP)
            top.geometry("%dx%d+0+0" % (sw, sh))
            cv = tk.Canvas(top, width=sw, height=sh, bg=TRANSP, highlightthickness=0, bd=0)
            cv.pack()
            W, H, n = sw, sh, 170
        except tk.TclError:  # fallback: confetti only inside the message window
            if top is not None:
                top.destroy()
            top = None
            if fallback is None:
                return
            cv = fallback
            W, H, n = int(cv.cget("width")), int(cv.cget("height")), 60
        self.confetti_win, self.confetti_cv = top, cv
        parts = []
        for _ in range(n):
            w, h = random.uniform(6, 11), random.uniform(8, 15)
            x, y = random.uniform(0, W), random.uniform(-H * 0.8, 0)
            col = random.choice(CONFETTI)
            parts.append({"id": cv.create_rectangle(x, y, x + w, y + h, fill=col, outline=col),
                          "x": x, "y": y, "w": w, "h": h, "vx": random.uniform(-1.2, 1.2),
                          "vy": random.uniform(1, 3), "a": random.uniform(0, 6.28),
                          "spin": random.uniform(-0.3, 0.3), "ph": random.uniform(0, 6.28)})
        self.confetti_running = True
        t0 = time.time()

        def step():
            if not self.confetti_running:
                return
            try:
                alive = 0
                for q in parts:
                    q["vy"] = min(q["vy"] + 0.16, 5.5)
                    q["x"] += q["vx"] + math.sin(q["y"] / 28 + q["ph"]) * 0.9
                    q["y"] += q["vy"]
                    q["a"] += q["spin"]
                    wd = max(1.0, q["w"] * abs(math.cos(q["a"])))
                    cv.coords(q["id"], q["x"] - wd / 2, q["y"], q["x"] + wd / 2, q["y"] + q["h"])
                    if q["y"] < H + 20:
                        alive += 1
                if alive == 0 or time.time() - t0 > 9:
                    self.stop_confetti()
                    return
            except tk.TclError:
                self.confetti_running = False
                return
            self.root.after(30, step)
        step()

    def stop_confetti(self):
        was = self.confetti_running or self.confetti_win is not None
        self.confetti_running = False
        if not was:
            return
        try:
            if self.confetti_win is not None:
                self.confetti_win.destroy()
            elif getattr(self, "confetti_cv", None) is not None:
                self.confetti_cv.delete("all")
        except tk.TclError:
            pass
        self.confetti_win = None
        self.confetti_cv = None

    # ---- system tray icon ----
    def start_tray(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            img = Image.new("RGBA", (64, 64), (0, 0, 128, 255))
            d = ImageDraw.Draw(img)
            d.rectangle([1, 1, 62, 62], outline=(255, 255, 255, 255), width=2)
            d.line([(14, 34), (27, 47), (50, 17)], fill=(255, 255, 255, 255), width=8)
            q = self.cmds
            menu = pystray.Menu(
                pystray.MenuItem("Open checklist", lambda i, it: q.put("open"), default=True),
                pystray.MenuItem("Parking Lot (ideas)", lambda i, it: q.put("ideas")),
                pystray.MenuItem("Quick idea", lambda i, it: q.put("quick_idea")),
                pystray.MenuItem("Quick side quest", lambda i, it: q.put("quick_side")),
                pystray.MenuItem("Focus / Fun timer: start or pause", lambda i, it: q.put("pomo_toggle")),
                pystray.MenuItem("Cue cards (recording)", lambda i, it: q.put("cue_toggle")),
                pystray.MenuItem("Edit list", lambda i, it: q.put("edit")),
                pystray.MenuItem("End class early", lambda i, it: q.put("end_class")),
                pystray.MenuItem("Class schedule", lambda i, it: q.put("sched")),
                pystray.MenuItem("Show/hide side quests", lambda i, it: q.put("side_hide")),
                pystray.MenuItem("Side quests click-through", lambda i, it: q.put("side_lock")),
                pystray.MenuItem("Preview celebration", lambda i, it: q.put("preview")),
                pystray.MenuItem("Quit", lambda i, it: q.put("quit")),
            )
            self.tray = pystray.Icon("mustdo", img, "MUSTDO - daily checklist", menu)
            self.tray.run_detached()
            return True
        except Exception:
            self.tray = None
            return False

    def update_tray(self):
        if not self.tray:
            return
        try:
            act = self.active_tasks()
            done = sum(1 for t in act if t["done"])
            self.tray.title = "MUSTDO: %d/%d done today" % (done, len(act))
        except Exception:
            pass

    def poll(self):
        try:
            while True:
                self.handle(self.cmds.get_nowait())
        except queue.Empty:
            pass
        except tk.TclError:
            return
        self.root.after(200, self.poll)

    def handle(self, cmd):
        if cmd == "quit":
            self.quit_app()
            return
        if cmd == "end_class":
            self.end_class()
            return
        if cmd == "side_hide":
            self.shade_click()
            return
        if cmd == "side_lock":
            self.float_locked = not self.float_locked
            self.update_float()
            return
        if cmd == "preview":
            self.manual_open = self.auto_close_edit = False
            self.celebrate()
            self.render()
            return
        if cmd == "quick_idea":
            self.show_quick_idea()
            return
        if cmd == "quick_side":
            self.show_quick_side()
            return
        if cmd == "pomo_toggle":
            self.pomo_toggle()
            return
        if cmd in ("cue_toggle", "cue_next", "cue_prev"):
            self.cue_command(cmd)
            return
        self.manual_open = True
        self.float_hidden = False
        self.auto_close_edit = False
        self.view = "main"
        if cmd == "edit":
            self.editing = True
            self.auto_close_edit = True
        elif cmd == "sched":
            self.view = "schedule"
        elif cmd == "ideas":
            self.view = "ideas"
        self.render()

    # ---- clock ----
    def tick(self):
        try:
            now = time.time()
            if self.s["date"] != today():  # new day (midnight): everything unchecked, window comes back
                save(self.s)
                self.s = load()
                self.congrats_until = 0
                self.manual_open = self.editing = self.auto_close_edit = False
                self.view = "main"
                self.alerted.clear()
                self.was_done = self.all_done()
                self.last_key = ""
                self.side_seen = {t["id"] for t in self.side_visible_list()}
            if self.s.get("morning") != today() and self.morning_win is None and self.mode() != "class":
                self.show_morning()
            fire = False
            if self.mode() not in ("class", "skip"):
                # a scheduled side quest just reached its day / time: bring the list back and beep
                vis_ids = {t["id"] for t in self.side_visible_list()}
                new_ids, self.side_seen = vis_ids - self.side_seen, vis_ids
                if any(t["id"] in new_ids and is_sched(t) and not t["done"] for t in self.s["side"]):
                    self.float_hidden = False
                    fire = True
                for t in self.active_tasks():
                    if t["endAt"] and not t["done"] and t["endAt"] <= now and t["id"] not in self.alerted:
                        self.alerted.add(t["id"])
                        fire = True
                for t in self.s["side"]:
                    e = t.get("endAt")
                    if e and not t["done"] and e <= now and t["id"] not in self.alerted:
                        self.alerted.add(t["id"])
                        self.float_hidden = False   # make sure the list is visible again
                        self.unlock_if_idle()       # so the buttons are clickable
                        self.show_timeup(t)
                        fire = True
                
                # Auto-Inspo 10 Minute Idle Check
                if not self.all_done() and self.side_pending() and not self.side_running() and not self.nag_open:
                    self.idle_seconds += 1
                    if self.idle_seconds >= 600: # 10 minutes
                        self.idle_seconds = 0
                        self.show_nag("idle", "auto")
                elif self.side_running() or self.nag_open:
                    self.idle_seconds = 0
            for tid, (tw, tt) in list(self.timeups.items()):   # close popups that were answered elsewhere
                if tt not in self.s["side"] or tt["done"] or not tt.get("endAt") or tt["endAt"] > now:
                    self.close_timeup(tid)
            if self.class_pop is not None and self.mode() != "class":
                self.close_class_pop()
            if fire:
                self.notify()
            if fire or self.mode_key() != self.last_key:
                self.render()
            else:
                for lb, fn in self.dyn + self.float_dyn:
                    try:
                        lb.config(text=fn())
                    except tk.TclError:
                        pass
                if self.class_lbl is not None and self.class_fn is not None:
                    try:
                        self.class_lbl.config(text=self.class_fn())
                    except tk.TclError:
                        pass
                if self.nag_lbl is not None and self.nag_fn is not None:
                    try:
                        self.nag_lbl.config(text=self.nag_fn())
                    except tk.TclError:
                        pass
                # keep whichever window is showing on top of everything
                for w in [self.win, self.pill, self.float, self.xwin, self.shade, self.pomo_win, self.nag, self.class_pop] + [x[0] for x in self.timeups.values()] + [self.morning_win, self.cue_win, self.idea_win, self.qs_win, self.pomo_alert, self.nudge_win, self.recap_win, self.label_win]:
                    if w is not None and w.state() == "normal":
                        w.attributes("-topmost", True)
                        w.lift()
            self.pomo_tick(now)
            self.nudge_tick(now)
            self.recap_tick(now)
            self.check_distraction(now)
        except tk.TclError:
            return  # app is closing
        except Exception:
            pass
        self.root.after(1000, self.tick)


if __name__ == "__main__":
    app = App()
    app.root.mainloop()
