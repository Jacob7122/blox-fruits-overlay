#!/usr/bin/env python3
"""Blox Fruits overlay for Sober and Roblox on Windows: shows your leveling speed on top of the game. It only reads the screen."""
import math
import signal
import sys
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAction, QColor, QDesktopServices, QGuiApplication, QIcon, QPainter, QPen,
                           QPixmap, QPolygonF)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMenu, QMessageBox, QPushButton, QSlider, QSpinBox, QSystemTrayIcon, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

import core
import themes
from reader import Reader, Screen, overlaps

WINDOWS = sys.platform == "win32"
GAME = "Roblox" if WINDOWS else "Sober"
if WINDOWS:
    import winsys
    Screen = winsys.WinScreen

KEYS = ["F7", "F8", "F9", "F10", "Home", "End", "Insert", "Pause"]
DEFAULTS = dict(x=None, y=None, opacity=88, scale=100, locked=False, target=700, build="Fruit", setup="My setup",
                points={}, damage={}, found=[], key_hide="F7", key_lock="F8", theme="Compass", alerts=True,
                unwatched=[], marks={}, katana={})


def checked(saved, builds):
    """The saved settings, with anything damaged or out of range put back to normal."""
    c = dict(DEFAULTS)
    for k, v in (saved if isinstance(saved, dict) else {}).items():
        want = DEFAULTS.get(k)
        if k in ("x", "y"):
            good = type(v) is int
        elif k == "marks":
            good = isinstance(v, dict) and all(isinstance(m, list) and len(m) == 2 and all(type(n) in (int, float) and math.isfinite(n) for n in m)
                                               and m[0] <= m[1] for m in v.values())
        elif k in ("points", "damage", "katana"):
            good = isinstance(v, dict) and all(type(n) in (int, float) and 0 <= n < math.inf for n in v.values())
        else:
            good = k in DEFAULTS and type(v) is type(want)
        if good:
            c[k] = v
    c["opacity"], c["scale"] = min(max(c["opacity"], 25), 100), min(max(c["scale"], 80), 180)
    c["theme"] = c["theme"] if c["theme"] in themes.THEMES else DEFAULTS["theme"]
    c["build"] = c["build"] if c["build"] in builds else next(iter(builds))
    if c["key_hide"] not in KEYS or c["key_lock"] not in KEYS or c["key_hide"] == c["key_lock"]:
        c["key_hide"], c["key_lock"] = DEFAULTS["key_hide"], DEFAULTS["key_lock"]
    return c


def middle(a, b, c):
    """b, if it fits between the readings before and after it. One bad picture, too high or too low, never passes."""
    if not (a and b and c) or c.level - a.level > 25:
        return None
    a_, b_, c_ = ((x.level, x.exp) for x in (a, b, c))
    return b if a_ <= b_ <= c_ else None


class Watcher(QObject):
    """Reads the screen about once a second, away from the window's own work."""
    seen = Signal(object)

    def __init__(self, data):
        super().__init__()
        self.data, self.avoid, self.stop = data, None, threading.Event()
        self.plate_id, self.buried = None, False        # our own window, and whether something covers it
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        reader, screen, two, one = Reader(self.data), None, (0, None), (0, None)
        while not self.stop.wait(0.7):
            try:
                screen = screen or Screen()
                rect, shown, above = screen.find()
                state, r = "no game", None
                if rect:
                    box = screen.strip(rect)
                    if not shown:
                        state = "hidden"
                    elif not screen.inside(box):
                        state = "offscreen"
                    elif self.avoid and overlaps(box, self.avoid):
                        state = "me"
                    elif any(overlaps(box, a) for a in above):
                        state = "covered"
                    else:
                        r = reader.read(screen.grab(box), rect[2:])
                        state = "unreadable" if not r else "ok" if r.sure else "unknown"
                good = None
                if r and r.sure:
                    good = middle(two[1], one[1], r)
                    at, two, one = one[0], one, (time.time(), r)
                self.buried = bool(self.plate_id and self.avoid and screen.covered(self.plate_id, self.avoid))
                if not self.stop.is_set():
                    self.seen.emit((at if good else time.time(), state, good, rect))
            except Exception as e:
                print("screen reading problem:", repr(e), file=sys.stderr)
                if screen:
                    screen.close()
                screen = None
                self.stop.wait(3)


class Hotkeys(QObject):
    """Two global keys. The system hands them to us; the game never sees them, and we never send any."""
    pressed = Signal(str)

    def __init__(self, keys):
        super().__init__()
        if WINDOWS:
            self.failed = winsys.listen(keys, self.pressed.emit)
            return
        from Xlib import X, XK, display, error
        self.failed = []
        self.d = display.Display()
        root, self.names = self.d.screen().root, {}
        for name, key in keys.items():
            code = self.d.keysym_to_keycode(XK.string_to_keysym(key))
            if not code:                                # 0 would mean "every key"
                self.failed.append(key)
                continue
            catch = error.CatchError(error.BadAccess)
            for mods in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
                root.grab_key(code, mods, True, X.GrabModeAsync, X.GrabModeAsync, onerror=catch)
            self.d.sync()
            if catch.get_error():
                self.failed.append(key)
            self.names[code] = name
        self.press, self.release = X.KeyPress, X.KeyRelease
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        let_go = {}
        while True:
            e = self.d.next_event()
            if e.type == self.release:
                let_go[e.detail] = e.time
            elif e.type == self.press and e.detail in self.names and e.time != let_go.get(e.detail):
                self.pressed.emit(self.names[e.detail])     # a held key repeats with the same time, and is skipped


def to_qt(box, screens):
    """Windows measures the game in real pixels. Qt scales the size of each screen, but not where it starts."""
    x, y, w, h = box
    for g, f in screens:
        if QRect(g.topLeft(), g.size() * f).contains(x, y):
            return round(g.x() + (x - g.x()) / f), round(g.y() + (y - g.y()) / f), round(w / f), round(h / f)
    return box


class Plate(QWidget):
    """The small panel over the game. themes.py draws it."""
    W = 330

    def __init__(self, app):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.X11BypassWindowManagerHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.app, self.grip = app, None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Blox Fruits overlay")
        self.refit()

    def refit(self):
        s = self.app.cfg
        k = s["scale"] / 100
        self.resize(round(self.W * k), round(themes.height(self.app.view()) * k))
        home = QGuiApplication.primaryScreen().geometry()          # first run: beside the game's own EXP bar
        spot = QRect(s["x"] if s["x"] is not None else home.x() + 440,
                     s["y"] if s["y"] is not None else home.bottom() - 144, self.width(), self.height())
        def seen(g):
            part = g.intersected(spot)
            return max(part.width(), 0) * max(part.height(), 0)
        on = max((g.geometry() for g in QGuiApplication.screens()), key=seen)
        if not seen(on):
            on = home
            spot.moveTo(home.x() + 440, home.bottom() - 144)
        spot.moveLeft(max(min(spot.x(), on.right() - spot.width() + 1), on.x()))
        spot.moveTop(max(min(spot.y(), on.bottom() - spot.height() + 1), on.y()))
        if self.grip is None:                                       # not while you are dragging it
            self.move(self.clear(spot, on))
        self.update()

    def clear(self, spot, on):
        """Where to put the panel so that it leaves the EXP text free: as saved, else above the text, else beside it."""
        if not self.app.game:
            return spot.topLeft()
        x, y, w, h = Screen.strip(self.app.game)
        if WINDOWS:
            x, y, w, h = to_qt((x, y, w, h), [(s.geometry(), s.devicePixelRatio()) for s in QGuiApplication.screens()])
        for at in (spot.topLeft(), QPoint(spot.x(), y - spot.height() - 4), QPoint(x + w + 4, spot.y())):
            box = QRect(at, spot.size())
            if on.contains(box) and not overlaps((box.x(), box.y(), box.width(), box.height()), (x, y, w, h)):
                return at
        return spot.topLeft()

    def lock(self, on):
        """Click-through: the window stops taking the mouse, so clicks reach the game."""
        if self.windowHandle():
            self.windowHandle().setFlag(Qt.WindowTransparentForInput, on)
        self.setCursor(Qt.ArrowCursor if on else Qt.SizeAllCursor)
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.grip = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.grip is not None:
            self.move(e.globalPosition().toPoint() - self.grip)

    def mouseReleaseEvent(self, e):
        self.grip = None
        self.app.cfg.update(x=self.x(), y=self.y())
        self.app.keep()

    def mouseDoubleClickEvent(self, e):
        self.app.open_book()

    def contextMenuEvent(self, e):
        self.app.menu.popup(e.globalPos())

    def paintEvent(self, _):
        a, p = self.app, QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.scale(a.cfg["scale"] / 100, a.cfg["scale"] / 100)
        themes.paint(p, a.theme, a.view(), a.cfg["locked"], a.cfg["opacity"], self.W)


def table(heads, stretch=0):
    t = QTableWidget(0, len(heads))
    t.setHorizontalHeaderLabels(heads)
    t.verticalHeader().hide()
    t.setAlternatingRowColors(True)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectRows)
    t.setShowGrid(False)
    t.horizontalHeader().setHighlightSections(False)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.Stretch)
    return t


def fill(t, rows, colors=None):
    t.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            it = t.item(i, j)               # a new cell makes the table measure itself again, which is slow with many days
            if not it:
                it = QTableWidgetItem()
                t.setItem(i, j, it)
            it.setText(str(v))
            it.setToolTip(str(v) if len(str(v)) > 20 else "")
            it.setData(Qt.ForegroundRole, colors[i] if colors and colors[i] else None)


def note(text):
    n = QLabel(text)
    n.setWordWrap(True)
    n.setObjectName("quiet")
    return n


def headline():
    n = QLabel()
    n.setWordWrap(True)
    n.setObjectName("say")
    return n


class Frame(QWidget):
    """A guide inside its themed border. themes.py draws the border; the child fills the hole."""

    def __init__(self, inner):
        super().__init__()
        self.inner, self.look, self.title, self.art, self.drawn = inner, "Compass", "", None, None
        inner.setParent(self)
        self.setMinimumSize(560, 330)
        self.later = QTimer(self, singleShot=True, interval=120, timeout=self.update)

    def wear(self, look, title):
        self.look, self.title = look, title
        self.update()

    def resizeEvent(self, _):
        left, top, right, bottom = themes.HOLE
        self.inner.setGeometry(self.rect().adjusted(left, top, right, bottom))
        self.later.start()

    def paintEvent(self, _):
        want = self.look, self.title, self.size(), self.devicePixelRatioF()
        if want != self.drawn and not (self.art and self.later.isActive()):     # while you drag, stretch the old picture
            self.art = QPixmap(self.size() * want[3])
            self.art.setDevicePixelRatio(want[3])
            self.art.fill(Qt.transparent)
            p = QPainter(self.art)
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
            themes.border(p, self.look, self.width(), self.height(), self.title)
            p.end()
            self.drawn = want
        QPainter(self).drawPixmap(self.rect(), self.art)


def wiki(url):
    return url.scheme() == "https" and url.host() == "blox-fruits.fandom.com"


# the wiki's own servers, and YouTube for videos in guides. A page asks some 250 others, all adverts and trackers
WIKI_PARTS = ("fandom.com", "wikia.nocookie.net", "youtube.com", "youtube-nocookie.com", "ytimg.com", "googlevideo.com")


def advert(url):
    """Everything from the web that is not a part of the wiki. So there is no list of adverts to keep up to date."""
    return url.scheme() in ("http", "https", "ws", "wss") and not ("." + url.host()).endswith(tuple("." + h for h in WIKI_PARTS))


def web_view(parent):
    """A small browser that stays on the wiki, or None if Qt's web part is not installed. Other links open outside."""
    try:
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings, QWebEngineUrlRequestInterceptor
        from PySide6.QtWebEngineWidgets import QWebEngineView
    except ImportError as e:
        print("no built-in web pages:", e, file=sys.stderr)
        return None

    class Page(QWebEnginePage):
        pressed, over = -9, ""

        def javaScriptAlert(self, *_):                      # no pop-up boxes over your game
            pass

        def javaScriptConfirm(self, *_):
            return False

        def javaScriptPrompt(self, *_):
            return False, ""

        def eventFilter(self, _, e):
            if e.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.KeyPress):
                self.pressed = time.monotonic()
            return False

        def outside(self, url):
            """Opens your browser, but only for the link you just clicked: an advert must not do it over your game."""
            if url.scheme() in ("http", "https") and time.monotonic() - self.pressed < 1 and url == QUrl(self.over):
                QDesktopServices.openUrl(url)

        def acceptNavigationRequest(self, url, kind, main):
            if main and not wiki(url) and url.toString() != "about:blank":
                if kind == QWebEnginePage.NavigationTypeLinkClicked:
                    self.outside(url)
                return False
            return True

    class NoAdverts(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info):
            info.block(advert(info.requestUrl()))

    view = QWebEngineView(parent)
    profile = QWebEngineProfile("wiki", QApplication.instance())     # keeps your choices on the site between starts
    profile.setPersistentStoragePath(str(core.STORE / "wiki"))
    profile.setCachePath(str(core.STORE / "wiki-cache"))
    view.adverts = NoAdverts(profile)       # without a name that lives on, Python drops it and nothing is blocked
    profile.setUrlRequestInterceptor(view.adverts)
    fit = QWebEngineScript()        # the page is narrow in here: fold away the site's own side menus and the empty advert boxes
    fit.setInjectionPoint(QWebEngineScript.DocumentReady)
    fit.setWorldId(QWebEngineScript.ApplicationWorld)
    fit.setSourceCode("const s = document.createElement('style'); s.textContent = "
                      "'.global-explore-navigation, .global-navigation, .page__right-rail, .fandom-ad-wrapper, .fandom-ad-sticky-container, fandom-ad, .featured-video-player-container { display: none !important }"
                      " .main-container { margin-left: 0 !important; width: 100% !important }'; document.head.append(s);")
    profile.scripts().insert(fit)
    page = Page(profile, view)
    page.newWindowRequested.connect(lambda r: page.load(r.requestedUrl()) if wiki(r.requestedUrl()) else page.outside(r.requestedUrl()))
    view.setPage(page)
    page.linkHovered.connect(lambda u: setattr(page, "over", u))
    page.setAudioMuted(True)
    view.settings().setUnknownUrlSchemePolicy(QWebEngineSettings.DisallowUnknownUrlSchemes)     # links cannot start programs
    for a in (QWebEnginePage.OpenLinkInNewTab, QWebEnginePage.OpenLinkInNewWindow):     # there are no tabs in here
        page.action(a).setVisible(False)
    view.settings().setAttribute(QWebEngineSettings.JavascriptCanOpenWindows, False)
    view.setZoomFactor(0.75)
    # clicks arrive at an inner widget, which the browser part may replace
    watch = lambda *_: view.focusProxy() and view.focusProxy().installEventFilter(page)
    watch()
    page.loadStarted.connect(watch)
    page.loadFinished.connect(watch)
    # out of sight for five minutes: give its memory to the game. Qt loads the page again when it is next shown
    rest = QTimer(page, singleShot=True, interval=300_000)
    rest.timeout.connect(lambda: page.setLifecycleState(QWebEnginePage.LifecycleState.Discarded))
    page.visibleChanged.connect(lambda shown: rest.stop() if shown else rest.start())
    return view


class Book(QWidget):
    """The logbook: everything that needs more room than the panel, plus the settings."""

    def __init__(self, app):
        super().__init__()
        self.app, self.busy = app, True
        self.setWindowTitle("Logbook - Blox Fruits overlay")
        self.setWindowIcon(app.icon)
        self.setMinimumSize(800, 520)
        self.resize(800, 580)
        self.tabs = QTabWidget()
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 10)
        box.addWidget(self.tabs)
        for name, make in (("Quests", self.route), ("Timers", self.timers), ("Triple Katana", self.katana), ("Guides", self.guides), ("Secrets", self.secrets), ("Stat points", self.stats), ("Setups", self.setups),
                           ("History", self.history), ("Settings", self.settings)):
            page = QWidget()
            make(page)
            self.tabs.addTab(page, name)
        self.busy = False
        self.tabs.currentChanged.connect(self.refresh)
        self.timer = QTimer(self, interval=1000, timeout=self.refresh)

    def showEvent(self, _):
        self.refresh()
        self.timer.start()

    def hideEvent(self, _):
        self.timer.stop()

    def set(self, **kw):
        if not self.busy:
            self.app.change(**kw)
            self.refresh()

    def route(self, page):
        v = QVBoxLayout(page)
        self.route_say = headline()
        self.route_t = table(["Level", "Quest enemy", "Island", "EXP", "When", "Unconfirmed"], 5)
        v.addWidget(self.route_say)
        v.addWidget(self.route_t)
        v.addWidget(note(f"Quest list checked {self.app.data.checked}. EXP is the reward without a boost. The overlay "
                         "cannot see which island you are on, so it shows where you should be. Bosses are bonus quests."))

    def timers(self, page):
        v, h, m = QVBoxLayout(page), QHBoxLayout(), QHBoxLayout()
        self.time_say = headline()
        self.time_t = table(["On panel", "Event", "Next", "Where"], 3)
        self.time_t.setSelectionMode(QTableWidget.SingleSelection)
        events = self.app.data.events
        self.dealer = next(i for i, e in enumerate(events) if e["name"] == self.app.data.ttk["dealer"])
        self.time_t.setRowCount(len(events))
        for i, e in enumerate(events):
            tick = QTableWidgetItem()
            tick.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            tick.setCheckState(Qt.Unchecked if e["name"] in self.app.cfg["unwatched"] else Qt.Checked)
            for j, it in enumerate((tick, QTableWidgetItem(e["name"]), QTableWidgetItem(), QTableWidgetItem(e["where"]))):
                self.time_t.setItem(i, j, it)
        self.time_how = note("")
        self.time_how.setMinimumHeight(56)
        self.time_how.setAlignment(Qt.AlignTop)
        self.began, self.forget_mark, hop = (QPushButton(t) for t in ("It started just now", "Clear this timer", "I changed server"))
        fresh = QPushButton("Brand new server")
        fresh.setToolTip("Press it right after you open a private server")
        fresh.clicked.connect(lambda: self.app.new_server() or self.refresh())
        self.began.clicked.connect(self.event_began)
        self.forget_mark.clicked.connect(lambda: self.mark_event(None))
        hop.clicked.connect(lambda: self.set(marks={}))
        hop.setToolTip("Clears every timer that belongs to one server")
        for w in (self.began, self.forget_mark, hop, fresh):
            h.addWidget(w)
        h.addStretch()
        self.hint = QComboBox()
        self.hint.addItems([x["says"] for x in self.app.data.hints])
        use = QPushButton("Set dealer timer")
        use.clicked.connect(lambda: self.app.manager_said(self.hint.currentIndex()) or self.refresh())
        m.addWidget(QLabel("The Manager said"))
        m.addWidget(self.hint, 1)
        m.addWidget(use)
        self.time_t.itemChanged.connect(self.watched)
        self.time_t.currentCellChanged.connect(lambda i, *_: self.about_event(i))
        v.addWidget(self.time_say)
        v.addWidget(self.time_t)
        v.addWidget(self.time_how)
        v.addLayout(h)
        v.addLayout(m)
        v.addWidget(note("Most events run on each server's own clock, which the overlay cannot see. Tell it once and it counts from "
                         "there. Press \"I changed server\" after you hop."))
        self.time_t.setCurrentCell(self.dealer, 1)

    def watched(self, item):
        if not self.busy and item.column() == 0:
            self.set(unwatched=[e["name"] for i, e in enumerate(self.app.data.events)
                                if self.time_t.item(i, 0).checkState() != Qt.Checked])

    def about_event(self, i):
        if i >= 0:
            e = self.app.data.events[i]
            self.time_how.setText(e["note"])
            self.began.setText("I just beat it" if "after" in e else "It started just now")
            for b in (self.began, self.forget_mark):
                b.setEnabled(e["clock"] == "server")

    def event_began(self):
        low, high = self.app.data.events[self.time_t.currentRow()].get("after", (0, 0))
        self.mark_event([time.time() + low * 60, time.time() + high * 60])

    def mark_event(self, span):
        self.app.mark(self.app.data.events[self.time_t.currentRow()], span)
        self.refresh()

    def katana(self, page):
        v, g, d = QVBoxLayout(page), QGridLayout(), self.app.data.ttk
        self.kat_say, self.kat_pay, self.kat = headline(), QLabel(), {}
        self.kat_pay.setWordWrap(True)
        for i, sword in enumerate(d["swords"]):
            have = self.app.cfg["katana"]
            got, skill = QCheckBox(f"I have {sword}"), QSpinBox(maximum=600, value=int(have.get(sword, 0)))
            got.setChecked(sword in have)
            skill.setEnabled(sword in have)
            got.toggled.connect(lambda on, skill=skill: skill.setEnabled(on))
            got.toggled.connect(self.save_katana)
            skill.valueChanged.connect(self.save_katana)
            self.kat[sword] = got, skill
            for j, w in enumerate((got, QLabel("Mastery"), skill, note(f"of {d['mastery']}"))):
                g.addWidget(w, i, j)
        g.setColumnStretch(3, 1)
        v.addWidget(self.kat_say)
        v.addWidget(self.kat_pay)
        v.addLayout(g)
        read = QPushButton("Read the wiki guide")
        read.clicked.connect(lambda: self.show_guide("True Triple Katana"))
        v.addWidget(read, 0, Qt.AlignLeft)
        v.addWidget(note("Where the sword dealer can appear:\n" + "\n".join("  \u2022 " + s for s in d["spots"])))
        v.addWidget(note(d["note"]))
        v.addStretch()

    def save_katana(self, *_):
        self.set(katana={s: skill.value() for s, (got, skill) in self.kat.items() if got.isChecked()})

    def guides(self, page):
        v, h = QVBoxLayout(page), QHBoxLayout()
        self.guide = QComboBox()
        self.guide.addItems([g["name"] for g in self.app.data.guides])
        self.guide.setMaxVisibleItems(20)
        self.guide.activated.connect(self.open_guide)
        self.back, self.guide_say = QPushButton("Back"), note("")
        outside = QPushButton("Open in my browser")
        outside.clicked.connect(lambda: QDesktopServices.openUrl(self.shown))
        h.addWidget(self.guide, 1)
        h.addWidget(self.back)
        h.addWidget(outside)
        self.web, self.guide_page, self.shown = None, page, self.guide_url()
        v.addLayout(h)
        v.addWidget(self.guide_say)

    def guide_url(self):
        return QUrl("https://blox-fruits.fandom.com/wiki/" + self.app.data.guides[self.guide.currentIndex()]["page"])

    def open_guide(self, i):
        """Shows guide i. The browser part starts here, the first time, because it needs a lot of memory."""
        if self.web is None:
            self.web = web_view(self) or note("The wiki cannot be shown in here, because Qt's web part is not installed. \"Open in my "
                                              "browser\" still works. To get it, " + ("run run-windows.bat" if WINDOWS else
                                              "on Arch or CachyOS: sudo pacman -S qt6-webengine") + ", then restart the overlay.")
            self.frame = Frame(self.web)
            self.guide_page.layout().addWidget(self.frame, 1)
            self.back.setEnabled(hasattr(self.web, "back"))
            if self.back.isEnabled():
                self.back.clicked.connect(self.web.back)
                self.web.urlChanged.connect(self.label_guide)
            else:
                self.web.setContentsMargins(20, 20, 20, 20)
        self.guide.setCurrentIndex(i)
        self.label_guide(self.guide_url())
        if hasattr(self.web, "load"):
            self.web.load(self.guide_url())

    def label_guide(self, url):
        """Name and border follow the page, also after Back or a link. A page that is no guide keeps the border."""
        self.shown = url
        name = url.path().removeprefix("/wiki/")
        i = next((i for i, g in enumerate(self.app.data.guides) if g["page"].split("#")[0] == name), None)
        if i is None:
            self.guide.setCurrentIndex(-1)
            self.guide_say.setText("")
            self.frame.wear(self.frame.look, name.replace("_", " "))
            return
        g = self.app.data.guides[i]
        self.guide.setCurrentIndex(i)
        self.guide_say.setText(g["needs"])
        self.frame.wear(g["theme"] if g["theme"] in themes.THEMES else self.app.cfg["theme"], g["name"])

    def show_guide(self, name):
        self.open_guide(self.guide.findText(name))
        self.tabs.setCurrentWidget(self.guide_page)

    def secrets(self, page):
        v = QVBoxLayout(page)
        self.sec_say = headline()
        self.sec_t = table(["Done", "Name", "Where", "When"], 1)
        self.sec_t.setSelectionMode(QTableWidget.SingleSelection)
        d = self.app.data
        self.sec_rows = [dict(q, kind="unlock", island=q["where"], when=f"from level {q['level']:,}") for q in d.unlocks]
        when = dict(any="any time", wait="starts after a while there", hour="on the hour", last="after all the others")
        self.sec_rows += [dict(q, kind="secret", when=when[q["when"]]) for q in d.secrets]
        self.sec_t.setRowCount(len(self.sec_rows))
        for i, q in enumerate(self.sec_rows):
            tick = QTableWidgetItem()
            tick.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            tick.setCheckState(Qt.Checked if q["name"] in self.app.cfg["found"] else Qt.Unchecked)
            self.sec_t.setItem(i, 0, tick)
            for j, text in enumerate((q["name"], q["island"], q["when"]), 1):
                self.sec_t.setItem(i, j, QTableWidgetItem(text))
        self.sec_how = QLabel()
        self.sec_how.setWordWrap(True)
        self.sec_how.setMinimumHeight(76)
        self.sec_how.setAlignment(Qt.AlignTop)
        self.sec_t.itemChanged.connect(self.ticked)
        self.sec_t.currentCellChanged.connect(lambda i, *_: self.explain(i))
        for w in (self.sec_say, self.sec_t, self.sec_how, note(d.secret_rules)):
            v.addWidget(w)
        self.sec_t.setCurrentCell(0, 1)

    def ticked(self, item):
        if not self.busy and item.column() == 0:
            self.set(found=[q["name"] for i, q in enumerate(self.sec_rows)
                            if self.sec_t.item(i, 0).checkState() == Qt.Checked])

    def explain(self, i):
        if i >= 0:
            q = self.sec_rows[i]
            self.sec_how.setText(q["how"] + (f"<br><span style='color:{self.app.theme.mist.name()}'>{q['note']}</span>" if q["note"] else ""))

    def stats(self, page):
        c, v, g = self.app.cfg, QVBoxLayout(page), QGridLayout()
        self.build = QComboBox()
        self.build.addItems(self.app.data.builds)
        self.build.setCurrentText(c["build"])
        self.build.currentTextChanged.connect(lambda b: self.set(build=b))
        g.addWidget(QLabel("Main damage"), 0, 0)
        g.addWidget(self.build, 0, 1)
        self.points, self.point_say = {}, {}
        for i, s in enumerate(core.STATS, 1):
            box = QSpinBox(maximum=self.app.data.lv["cap"], value=c["points"].get(s, 0))
            box.valueChanged.connect(lambda n, s=s: self.set(points=dict(self.app.cfg["points"], **{s: n})))
            self.points[s], self.point_say[s] = box, note("")
            g.addWidget(QLabel("Blox Fruit" if s == "fruit" else s.capitalize()), i, 0)
            g.addWidget(box, i, 1)
            g.addWidget(self.point_say[s], i, 2)
        g.setColumnStretch(2, 1)
        self.stat_say = headline()
        v.addWidget(self.stat_say)
        v.addLayout(g)
        v.addWidget(note("Type your points from the game's Menu > Stats. They are not on screen while you play, so the "
                         "overlay cannot read them. The split between stats is a suggestion you can change in gamedata.toml."))
        v.addStretch()

    def setups(self, page):
        v, h = QVBoxLayout(page), QHBoxLayout()
        self.setup = QComboBox(editable=True)
        self.setup.lineEdit().editingFinished.connect(lambda: self.pick(self.setup.currentText()))
        self.setup.activated.connect(lambda _: self.pick(self.setup.currentText()))
        h.addWidget(QLabel("I am using"))
        h.addWidget(self.setup, 1)
        v.addLayout(h)
        self.setup_t = table(["Setup", "Time tested", "Time per kill", "EXP per hour", "Damage per second"], 0)
        v.addWidget(self.setup_t)
        d = QHBoxLayout()
        self.dmg, self.sec = QSpinBox(maximum=99999999), QLineEdit()
        self.sec.setPlaceholderText("seconds")
        self.sec.setMaximumWidth(90)
        add = QPushButton("Save damage")
        add.clicked.connect(self.save_damage)
        forget = QPushButton("Clear results")
        forget.clicked.connect(self.forget)
        for w in (QLabel("My combo does"), self.dmg, QLabel("damage in"), self.sec, add):
            d.addWidget(w)
        d.addStretch()
        d.addWidget(forget)
        v.addLayout(d)
        v.addWidget(note("Name a setup, fight the same enemies for five minutes or more, then switch the name and repeat. "
                         "Time per kill comes from your EXP going up and includes walking; kills at the same "
                         "moment are worked out from the EXP. Damage numbers in the game move and fade too fast to read, so type those in."))

    def history(self, page):
        v = QVBoxLayout(page)
        self.hist_say = headline()
        self.hist_t = table(["Day", "Played", "Levels", "EXP earned", "EXP per hour, no boost", "Kills", "Quests"], 0)
        v.addWidget(self.hist_say)
        v.addWidget(self.hist_t)
        v.addWidget(note("Speed is shown without the 2x boost, so a boosted day and a normal day compare fairly."))

    def settings(self, page):
        c, f = self.app.cfg, QFormLayout(page)
        f.setVerticalSpacing(11)
        self.target = QSpinBox(minimum=2, maximum=self.app.data.lv["grind_cap"], value=c["target"])
        self.target.valueChanged.connect(lambda n: self.set(target=n))
        f.addRow("Target level", self.target)
        for name, lo, key in (("See-through", 25, "opacity"), ("Size", 80, "scale")):
            s = QSlider(Qt.Horizontal, minimum=lo, maximum=100 if key == "opacity" else 180, value=c[key])
            s.setInvertedAppearance(key == "opacity")      # to the right means more see-through
            s.valueChanged.connect(lambda n, key=key: self.set(**{key: n}))
            f.addRow(name, s)
        self.look = QComboBox()
        self.look.addItems(themes.THEMES)
        self.look.setMaxVisibleItems(len(themes.THEMES))
        self.look.setCurrentText(c["theme"])
        self.look.currentTextChanged.connect(lambda n: self.set(theme=n))
        f.addRow("Theme", self.look)
        self.alerts = QCheckBox("Tell me five minutes before an event, and when it starts")
        self.alerts.setChecked(c["alerts"])
        self.alerts.toggled.connect(lambda on: self.set(alerts=on))
        f.addRow("Alerts", self.alerts)
        self.key_boxes = {}
        for name, key in (("Hide or show key", "key_hide"), ("Click-through key", "key_lock")):
            b = QComboBox()
            b.addItems(KEYS)
            b.setCurrentText(c[key])
            b.currentTextChanged.connect(lambda n, key=key: self.pick_key(key, n))
            self.key_boxes[key] = b
            f.addRow(name, b)
        f.addRow("", note("New keys work after you restart the overlay."))
        m = QHBoxLayout()
        m.setSpacing(6)
        self.m_level = QSpinBox(minimum=1, maximum=self.app.data.lv["cap"])
        self.m_exp = QSpinBox(maximum=2000000000, singleStep=1000)
        put = QPushButton("Use these")
        put.clicked.connect(lambda: self.app.manual(self.m_level.value(), self.m_exp.value()))
        for w in (QLabel("Level"), self.m_level, QLabel("EXP"), self.m_exp, put):
            m.addWidget(w)
        m.addStretch()
        f.addRow("Type it in", m)
        f.addRow("", note("Only needed if the overlay says it cannot read your EXP. Enter it again after a few minutes and "
                          "the speed is worked out from the two."))
        self.state = note("")
        f.addRow("Screen reading", self.state)

    def pick_key(self, key, name):
        if not self.busy:
            other = "key_lock" if key == "key_hide" else "key_hide"
            new = {key: name}
            if self.app.cfg[other] == name:                 # one key cannot do both jobs, so they swap
                new[other] = self.app.cfg[key]
                self.busy = True
                self.key_boxes[other].setCurrentText(new[other])
                self.busy = False
            self.set(**new)

    def pick(self, name):
        if name.strip() and name.strip() != self.app.cfg["setup"]:
            self.set(setup=name.strip()[:30])

    def save_damage(self):
        try:
            sec = float(self.sec.text().replace(",", "."))
        except ValueError:
            sec = 0
        if sec > 0 and self.dmg.value():
            self.set(damage=dict(self.app.cfg["damage"], **{self.app.cfg["setup"]: self.dmg.value() / sec}))
        else:
            self.sec.setFocus()

    def forget(self):
        if QMessageBox.question(self, "Clear results", "Delete the results of all setups?") == QMessageBox.Yes:
            self.app.forget_setups()
            self.refresh()

    def refresh(self):
        a = self.app
        self.busy = True
        tr, lvl = a.tracker, a.level()
        page = self.tabs.currentIndex()
        if page == 0:
            here, boss, nxt = a.data.route(lvl or 1)
            say = "Waiting to read your level." if not lvl else f"Do {here['enemy']} at {here['island']} now."
            if lvl and nxt:
                say += f" Move to {nxt['enemy']} at {nxt['island']} at level {nxt['level']:,}."
            if lvl and lvl >= a.data.lv["grind_cap"]:
                say = a.data.lv["secret_note"]
            self.route_say.setText(say)
            qs = a.data.quests
            at = max((i for i, q in enumerate(qs) if q["level"] <= (lvl or 1)), default=0)
            rows, colors = [], []
            for q in qs[max(at - 3, 0):at + 12]:
                when = "now" if q is here else "bonus now" if q is boss else "done" if q["level"] <= (lvl or 1) else core.clock(
                    tr.eta(q["level"])) if tr.ready else ""
                rows.append((f"{q['level']:,}", q["enemy"] + (" (boss)" if q["boss"] else ""), q["island"],
                             core.short(q["exp"]), when, q["note"]))
                colors.append(a.theme.brass if q is here else a.theme.foam if q is boss else a.theme.mist if q["level"] <= (lvl or 1) else None)
            fill(self.route_t, rows, colors)
        elif page == 1:
            soon = []
            for i, e in enumerate(a.data.events):
                start = a.next_start(e)
                text, state = core.countdown(e, start, time.time())
                if start and e["name"] not in a.cfg["unwatched"]:
                    soon.append((start[1], e["name"], text))
                color = {"now": a.theme.coral, "soon": a.theme.brass, "wait": a.theme.sail, "idle": a.theme.mist}[state]
                self.time_t.item(i, 2).setText(text)
                for j in (1, 2, 3):
                    self.time_t.item(i, j).setForeground(color)
            self.time_say.setText("{1}: {2}.".format(*min(soon)) if soon else "No timer is running.")
        elif page == 2:
            say, pay = core.katana(a.data.ttk, a.cfg["katana"])
            if lvl and lvl < 700:
                say = "First reach the Second Sea at level 700 (steps on the Secrets page). Then: " + say
            self.kat_say.setText(say)
            dealer = a.data.events[self.dealer]
            self.kat_pay.setText(f"Still to pay: {pay:,} Beli. Sword dealer: {core.countdown(dealer, a.next_start(dealer), time.time())[0]}.")
        elif page == 3:
            if self.web is None:
                self.open_guide(0)
        elif page == 4:
            found = a.cfg["found"]
            n = sum(q["name"] in found for q in a.data.secrets)
            wake = 60 - time.localtime().tm_min
            self.sec_say.setText(f"{n} of {len(a.data.secrets)} Island Secrets done, worth {n * 5} levels. "
                                 f"Awakened bosses can wake in {wake} min.")
            self.explain(self.sec_t.currentRow())           # its note carries the theme's colour
            for i, q in enumerate(self.sec_rows):
                c = a.theme.mist if q["name"] in found else a.theme.brass if q["kind"] == "unlock" and (lvl or 1) >= q["level"] else a.theme.sail
                for j in (1, 2, 3):
                    self.sec_t.item(i, j).setForeground(c)
        elif page == 5:
            have, d = a.cfg["points"], a.data
            best, gap, wasted = d.advise(a.cfg["build"], have, lvl or 1)
            name = lambda s: "Blox Fruit" if s == "fruit" else s.capitalize()
            say = f"Put your next points in {name(best)}." if best and sum(have.values()) else "Type in your points to get advice."
            if wasted:
                say += " " + ", ".join(f"{name(s)} has {n:,}" for s, n in wasted.items()) + " that this build does not use."
            self.stat_say.setText(say)
            for s, n in self.point_say.items():
                share = d.builds[a.cfg["build"]].get(s)
                n.setText(d.stats[s] + (f". Aim for {share}% of your points." if share else ". Not used by this build."))
        elif page == 6:
            all_, rows = a.setup_results(), []
            for n in a.cfg["damage"]:
                all_.setdefault(n, dict(seconds=0.0, base=0.0, kills=0))
            for n, s in sorted(all_.items(), key=lambda i: -(i[1]["base"] / max(i[1]["seconds"], 1))):
                ok = s["seconds"] >= 60 and s["kills"]
                m, sec = divmod(round(s["seconds"]), 60)
                rows.append((n, f"{m} min {sec:02d} s", f"{s['seconds'] / s['kills']:.1f} s" if ok else "needs more time",
                             core.short(s["base"] / s["seconds"] * 3600) if ok else "",
                             core.short(a.cfg["damage"][n]) if n in a.cfg["damage"] else "not entered"))
            fill(self.setup_t, rows, [a.theme.brass if r[0] == a.cfg["setup"] else None for r in rows])
            if not self.setup.count() or not self.setup.hasFocus() and not self.setup.lineEdit().hasFocus():
                self.setup.clear()
                self.setup.addItems(sorted(set(all_) | {a.cfg["setup"]}))
                self.setup.setCurrentText(a.cfg["setup"])
        elif page == 7:
            ds = core.days(core.keep_session(list(a.history), tr.record()))
            say = "Your first session is being recorded." if len(ds) < 2 else ""
            if len(ds) >= 2:
                change = ds[0]["speed"] / max(ds[1]["speed"], 1) * 100 - 100
                say = f"Your latest day was {abs(change):.0f}% {'faster' if change >= 0 else 'slower'} than the one before."
            self.hist_say.setText(say)
            fill(self.hist_t, [(d["day"], core.clock(d["seconds"]), f"+{d['levels']}", core.short(d["exp"]),
                                core.short(d["speed"]), d["kills"], d["quests"]) for d in ds])
        else:
            self.state.setText(a.status_words())
        self.busy = False


class App(QObject):
    def __init__(self, qt):
        super().__init__()
        self.qt, self.data = qt, core.GameData()
        self.cfg = checked(core.load("settings.json", {}), self.data.builds)
        self.keys_now = self.cfg["key_hide"], self.cfg["key_lock"]
        self.typed, self.drawn = False, None
        self.history = core.load("sessions.json", [])
        self.old_setups = core.load("setups.json", {})
        self.tracker = core.Tracker(self.data, self.cfg["setup"])
        self.state, self.last_ok, self.hidden, self.moved = "no game", 0, False, {}
        self.icon, self.states, self.game = self.draw_icon(), {}, None
        qt.setStyleSheet(self.sheet())
        self.menu = QMenu()
        self.menu.setStyleSheet(self.sheet())
        for text, do in (("Open logbook", self.open_book), ("Hide or show", self.toggle), ("Click-through on or off", self.toggle_lock),
                         ("Start a new session", self.new_session), ("Quit", self.quit)):
            act = QAction(text, self.menu)
            act.triggered.connect(lambda _=False, do=do: do())
            self.menu.addAction(act)
        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setToolTip("Blox Fruits overlay")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda why: self.open_book() if why == QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.plate, self.book = Plate(self), None
        self.plate.show()
        self.plate.lock(self.cfg["locked"])
        self.keys = Hotkeys(dict(hide=self.cfg["key_hide"], lock=self.cfg["key_lock"]))
        self.keys.pressed.connect(lambda n: self.toggle() if n == "hide" else self.toggle_lock())
        self.watch = Watcher(self.data)
        self.watch.plate_id = int(self.plate.winId())
        self.watch.seen.connect(self.saw)
        self.tick = QTimer(self, interval=1000, timeout=self.beat)
        self.tick.start()
        self.saver = QTimer(self, interval=30000, timeout=self.store)
        self.saver.start()

    @property
    def theme(self):
        return themes.THEMES[self.cfg["theme"]]

    def sheet(self):
        return themes.style(self.theme)

    @staticmethod
    def draw_icon():
        m = QPixmap(64, 64)
        m.fill(Qt.transparent)
        p = QPainter(m)
        p.setRenderHint(QPainter.Antialiasing)
        c0 = themes.THEMES["Compass"]
        p.setBrush(c0.deep)
        p.setPen(QPen(c0.brass, 5))
        p.drawEllipse(QRectF(5, 5, 54, 54))
        p.translate(32, 32)
        p.rotate(35)
        p.setPen(Qt.NoPen)
        for c, s in ((c0.coral, -1), (c0.sail, 1)):
            p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(0, 21 * s), QPointF(-7, 0), QPointF(7, 0)]))
        p.end()
        return QIcon(m)

    def level(self):
        return self.tracker.last[1] if self.tracker.last else None

    def saw(self, what):
        t, self.state, r, rect = what
        if rect and rect != self.game:
            self.game = rect
            self.plate.refit()
        if r:
            if self.tracker.last and time.localtime(t).tm_yday != time.localtime(self.tracker.last[0]).tm_yday:
                self.new_session()                          # a new day gets its own line in the history
            was, self.typed = self.level(), False
            self.last_ok = t
            self.tracker.feed(t, r.level, r.exp, r.boosted, r.boost_left)
            self.reached(was, r.level, t)
            self.redraw()

    def reached(self, was, now, t):
        if was and now > was:
            q = self.data.route(now)[0]
            if q and was < q["level"] <= now:
                self.moved = dict(quest=q, until=t + 180)

    def manual(self, level, exp):
        t, was = time.time(), self.level()
        tr = self.tracker
        if exp >= self.data.need(level):
            exp = self.data.need(level) - 1
        if tr.last and (tr.gain(level, exp) < 0 or level > tr.last[1] + 25):
            self.new_session()                              # a corrected typing mistake, or another account
        if tr.last and self.typed and t - tr.last[0] > core.AWAY:
            # two typed readings: spread the EXP evenly over the time between them
            t0, l0, e0 = tr.last
            got, n = tr.gain(level, exp), math.ceil((t - t0) / 20)
            for i in range(1, n + 1):
                lv, left = l0, e0 + got * i // n
                while left >= self.data.need(lv):
                    left -= self.data.need(lv)
                    lv += 1
                tr.feed(t0 + (t - t0) * i / n, lv, left, typed=True)
        else:
            tr.feed(t, level, exp, typed=True)
        self.last_ok, self.typed = t, True
        self.reached(was, level, t)
        self.plate.update()

    def next_start(self, event):
        return core.next_start(event, self.cfg["marks"].get(event["name"]), time.time())

    def mark(self, event, span):
        """Remembers when this event started on this server. None forgets it."""
        marks = {k: v for k, v in self.cfg["marks"].items() if k != event["name"]}
        self.states.pop(event["name"], None)                # a timer you just set is no news to you
        self.change(marks=dict(marks, **{event["name"]: span}) if span else marks)

    def new_server(self):
        now = time.time()
        self.states = {}
        self.change(marks={e["name"]: [now + m * 60 for m in ([e["weekend"]] * 2 if core.weekend(e, now) else e["new_server"])]
                           for e in self.data.events if "new_server" in e})

    def manager_said(self, i):
        now, low, high = time.time(), *self.data.hints[i]["minutes"]
        event = next(e for e in self.data.events if e["name"] == self.data.ttk["dealer"])
        new, old = [now + low * 60, now + high * 60], self.cfg["marks"].get(event["name"])
        if low > 0 and old and old[0] + (event["every"][0] - high) * 60 <= now < old[1] + event["stay"] * 60:
            return self.mark(event, new)                    # he may mean the visit after the one we knew: start afresh
        both = core.narrow(old, new)                        # two clues about one visit, else perhaps about the next one
        self.mark(event, both if both != new else core.narrow(self.next_start(event), new))

    def timers(self):
        """Up to three running timers for the panel: the sword dealer while you still need swords, then the nearest."""
        now, out, ttk = time.time(), [], self.data.ttk
        hunting = len(self.cfg["katana"].keys() & set(ttk["swords"])) < len(ttk["swords"])
        for e in self.data.events:
            start = self.next_start(e)
            text, state = core.countdown(e, start, now)
            if start and e["name"] not in self.cfg["unwatched"]:
                out.append((not (hunting and e["name"] == ttk["dealer"]), start[1], e["name"], text, state))
        return [x[2:] for x in sorted(out)[:3]]

    def announce(self):
        """One message for everything that is close or has just started."""
        news = []
        for e in self.data.events:
            text, state = core.countdown(e, self.next_start(e), time.time())
            was, self.states[e["name"]] = self.states.get(e["name"]), state
            if was and state != was and state in ("soon", "now") and text != "may be here" and e["name"] not in self.cfg["unwatched"]:
                when = "has started" if state == "now" else "starts " + text if text.startswith("within") else "starts in " + text
                if e["clock"] == "date":                        # its name already says what happens
                    when = "now" if state == "now" else "in " + text
                news.append((e["name"], f"{when}. {e['where']}"))
        if news and self.cfg["alerts"]:
            self.tray.showMessage(", ".join(n for n, _ in news), "\n".join(f"{n} {t}" for n, t in news), self.icon)

    def view(self):
        tr, lvl, now = self.tracker, self.level(), time.time()
        v = dict(level="--", percent="", part=None, live=False, move=False, tip=False, here="", next="", goal="",
                 timers=self.timers())
        if not lvl:
            v["head"], v["speed"] = {
                "no game": (f"Waiting for {GAME}", "Open Blox Fruits to begin"),
                "hidden": ("Game is hidden", f"Bring {GAME} back to begin"),
                "me": ("Move me please", "I am covering your EXP text"),
                "covered": ("EXP is covered", "Another window is over it"),
                "offscreen": ("EXP is off screen", "Move the game window fully on screen"),
                "unknown": ("Unknown level", "The game's EXP table has changed"),
            }.get(self.state, ("Looking for EXP", "It shows once you have spawned"))
            hide, lock = self.keys_now
            v["here"] = f"Press {lock} to unlock me" if self.cfg["locked"] else "Double-click for the logbook"
            v["next"] = f"{hide} hides, {lock} click-through"
            return v
        exp, need = tr.last[2], self.data.need(lvl)
        v.update(level=str(lvl), part=exp / need, percent=f"{int(100 * exp / need)}%", live=now - self.last_ok < 8)
        up, rate = tr.eta(lvl + 1), tr.rate()
        if lvl >= self.data.lv["grind_cap"]:
            v.update(head="Max grind level", speed="Island Secrets give the rest")
            return v
        v["head"] = "Measuring speed" if rate is None else "No EXP lately" if not rate else f"Level up in {core.clock(up)}"
        if not v["live"]:
            v["speed"] = {"no game": f"Paused, {GAME} is closed", "hidden": "Paused, game is hidden", "me": "Paused, I cover your EXP",
                          "covered": "Paused, EXP is covered", "offscreen": "Paused, EXP is off screen",
                          "unknown": "Paused, unknown level"}.get(self.state, "Paused, cannot see EXP")
        elif rate is None:
            v["speed"] = f"{core.short(need - exp)} EXP to go"
        else:
            v["speed"] = f"{core.short(rate)} EXP/h, {tr.levels_per_hour():.1f} levels/h" + (" (2x)" if tr.boosted else "")
        goal = self.cfg["target"]
        v["goal"] = f"Level {goal:,} reached" if lvl >= goal else f"About {core.clock(tr.eta(goal))} to level {goal:,}" if rate else f"Target level {goal:,}"
        here, _, nxt = self.data.route(lvl)
        if self.moved and now < self.moved["until"]:
            v.update(move=True, here=f"Move now: {here['enemy']}", next=here["island"])
            return v
        v["here"] = here["enemy"] + ", " + here["island"]
        if nxt:
            n = nxt["level"] - lvl
            v["next"] = f"Next: {nxt['enemy']} in {n} level{'s' if n > 1 else ''}"
        turns = [(v["next"], False)]                  # the last line takes turns between what is worth knowing
        worth = tr.quest_worth(here["exp"])
        if worth:
            turns.append((f"Quest pays as much as {worth} kills", True))
        left = sum(q["island"] == here["island"] and q["name"] not in self.cfg["found"] for q in self.data.secrets)
        if left:
            turns.append((f"{left} secret{'s' if left > 1 else ''} left on this island", False))
        v["next"], v["tip"] = turns[int(now / 8) % len(turns)]
        return v

    def status_words(self):
        words = {"ok": "Working.", "no game": f"{GAME} is not open.", "hidden": "The game window is minimized.",
                 "me": "The overlay is covering your EXP text. Drag it somewhere else.",
                 "covered": "Another window is covering your EXP text.",
                 "offscreen": "The bottom left of the game is off the screen, so the EXP text cannot be seen.",
                 "unknown": "The EXP text is readable, but its total matches no level in gamedata.toml. The game may have changed.",
                 "unreadable": "The EXP text is not visible right now (menu open, loading, or max level)."}[self.state]
        if self.keys.failed:
            words += f" The {' and '.join(self.keys.failed)} key is already used by another program: pick another one."
        return words

    def beat(self):
        self.announce()
        g = self.plate.frameGeometry()
        shown = self.plate.isVisible()
        spot = winsys.window_rect(int(self.plate.winId())) if WINDOWS else (g.x(), g.y(), g.width(), g.height())
        self.watch.avoid = spot if shown else None
        if shown:
            if self.watch.buried and not QApplication.activePopupWidget():
                self.plate.raise_()                         # only when something really covers it
            self.redraw()

    def redraw(self):
        """Repaints only when something to show has changed, so an idle overlay costs the game nothing."""
        now = self.view()
        if now != self.drawn:
            if not self.drawn or len(now["timers"]) != len(self.drawn["timers"]):
                self.plate.refit()                          # the timer strip came or went
            self.drawn = now
            self.plate.update()

    def toggle(self):
        self.plate.setVisible(not self.plate.isVisible())
        if self.plate.isVisible():
            self.plate.lock(self.cfg["locked"])
            self.plate.raise_()

    def toggle_lock(self):
        self.change(locked=not self.cfg["locked"])
        self.plate.lock(self.cfg["locked"])

    def open_book(self):
        self.book = self.book or Book(self)
        self.book.show()
        self.book.raise_()
        self.book.activateWindow()

    def change(self, **kw):
        self.cfg.update(kw)
        self.tracker.setup = self.cfg["setup"]
        if "theme" in kw:
            self.qt.setStyleSheet(self.sheet())
            self.menu.setStyleSheet(self.sheet())
        if kw.keys() & {"scale", "opacity"}:
            self.plate.refit()
        self.plate.update()
        self.keep()

    def keep(self):
        core.save("settings.json", self.cfg)

    def setup_results(self):
        out = {k: dict(v) for k, v in self.old_setups.items()}
        for n, s in self.tracker.setups.items():
            o = out.setdefault(n, dict(seconds=0.0, base=0.0, kills=0))
            for k in o:
                o[k] += s[k]
        return out

    def forget_setups(self):
        self.old_setups, self.tracker.setups = {}, {}
        self.change(damage={})
        core.save("setups.json", {})

    def store(self):
        core.keep_session(self.history, self.tracker.record())
        if self.history:
            core.save("sessions.json", self.history)
        if self.tracker.setups or self.old_setups:
            core.save("setups.json", self.setup_results())

    def new_session(self):
        self.store()
        self.old_setups = self.setup_results()
        self.tracker.reset()
        self.moved = {}
        self.plate.update()

    def quit(self):
        self.watch.stop.set()
        try:
            self.store()
            self.keep()
        except OSError as e:
            print("could not save:", e, file=sys.stderr)
        finally:
            self.watch.thread.join(2)
            self.qt.quit()


def alone():
    """Something to hold on to while we run, or None if the overlay is already running."""
    if WINDOWS:
        return winsys.single_instance()
    import fcntl
    lock = open(core.STORE / "running.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock
    except OSError:
        return None


def main():
    core.STORE.mkdir(parents=True, exist_ok=True)
    only = alone()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QGuiApplication.setAttribute(Qt.AA_ShareOpenGLContexts)          # the wiki pages need this before anything starts
    qt = QApplication(sys.argv)
    qt.setApplicationName("Blox Fruits overlay")
    qt.setQuitOnLastWindowClosed(False)
    if only is None:
        key = checked(core.load("settings.json", {}), core.GameData().builds)["key_hide"]
        QMessageBox.information(None, "Blox Fruits overlay", "The overlay is already running.\n\n"
                                f"If you cannot see it, press {key} or click the compass icon near the clock.")
        return 1
    try:
        core.GameData()
    except (OSError, ValueError, KeyError, TypeError) as e:
        QMessageBox.critical(None, "Blox Fruits overlay", f"gamedata.toml cannot be used, so the overlay did not start.\n\n{e}")
        return 1
    app = App(qt)
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
