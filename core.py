"""The maths: EXP per level, speed, time left, best quest, stat advice and session history. No screen, no window."""
import json
import math
import os
import time
import tomllib
from collections import deque
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = Path(os.environ.get("BLOX_OVERLAY_DATA") or (
    Path(os.environ["LOCALAPPDATA"]) / "blox-fruits-overlay" if os.name == "nt" else Path.home() / ".local/share/blox-fruits-overlay"))
AWAY = 30          # seconds without a reading after which the clock stops
WINDOW = 600       # "right now" speed looks at the last ten minutes of play
WARMUP = 60        # seconds of play before a speed is shown
STATS = ("melee", "defense", "sword", "gun", "fruit")


class GameData:
    def __init__(self, path=HERE / "gamedata.toml"):
        d = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        self.checked, self.lv, self.stats, self.builds, self.seas = (
            d["checked"], d["levels"], d["stats"], d["builds"], d["seas"])
        keys = ("level", "enemy", "island", "sea", "exp", "boss", "note")
        self.quests = [dict(zip(keys, q)) for q in d["quests"]["list"]]
        self.secrets = [dict(zip(("island", "name", "how", "when", "note"), s)) for s in d["secrets"]["list"]]
        self.unlocks = [dict(zip(("level", "name", "where", "how", "note"), s)) for s in d["unlocks"]["list"]]
        self.secret_rules = d["secrets"]["rules"]
        check_events(d["events"], d["ttk"]["dealer"])
        self.events, self.hints, self.ttk, self.guides = d["events"], d["dealer_hints"], d["ttk"], d["guides"]
        self.levels_by_need = {self.need(i): i for i in range(1, self.lv["cap"] + 1)}

    def need(self, level):
        return math.ceil(self.lv["exp_a"] * level ** self.lv["exp_b"] + self.lv["exp_c"])

    def to_go(self, level, exp, target):
        """EXP still missing from (level, exp) until target is reached."""
        return max(sum(self.need(i) for i in range(level, target)) - exp, 0) if target > level else 0

    def route(self, level):
        """(best normal quest now, a boss quest worth doing too, the next normal quest)."""
        plain = [q for q in self.quests if not q["boss"]]
        now = [q for q in plain if q["level"] <= level][-1:]
        boss = [q for q in self.quests if q["boss"] and now and now[0]["level"] <= q["level"] <= level][-1:]
        up = min((q["level"] for q in plain if q["level"] > level), default=None)
        nxt = [q for q in plain if q["level"] == up][-1:]           # two quests can open at one level: the last pays more
        return tuple((x[0] if x else None) for x in (now, boss, nxt))

    def quest_floor(self, level):
        """A single gain this big is a quest reward: half the smallest reward of your last three quests."""
        return min(q["exp"] for q in [q for q in self.quests if q["level"] <= level][-3:]) / 2

    def advise(self, build, have, level):
        """Which stat to raise next: the one furthest behind the build's shares. have: points per stat, typed in."""
        share = self.builds[build]
        pool = max(sum(have.get(s, 0) for s in STATS), 1) + self.stats["points_per_level"]
        gap = {s: pool * share.get(s, 0) / 100 - have.get(s, 0) for s in share if have.get(s, 0) < self.lv["cap"]}
        best = max(gap, key=gap.get) if gap else None
        wasted = {s: have[s] for s in STATS if have.get(s, 0) > 1 and s not in share}
        return best, gap, wasted


def seconds_for(exp, base_rate, boost_left=0):
    """Seconds to earn exp at base_rate (EXP per second without a boost) while 2x runs for boost_left more seconds."""
    if exp <= 0:
        return 0
    if base_rate <= 0:
        return None
    doubled = 2 * base_rate * (boost_left or 0)
    return exp / (2 * base_rate) if exp <= doubled else (boost_left or 0) + (exp - doubled) / base_rate


class Tracker:
    """Feed it readings; it works out speed, kills and time left."""

    def __init__(self, data, setup="My setup"):
        self.data, self.setup = data, setup
        self.reset()

    def reset(self):
        self.last = None                     # (time, level, exp)
        self.first = None                    # (level, exp) at the start of the session
        self.began = None
        self.boosted, self.boost_left = False, 0
        self.steps = deque()                 # (seconds, exp, exp without boost, kills) for the recent window
        self.window = [0.0, 0, 0.0, 0]
        self.total = dict(seconds=0.0, exp=0, base=0.0, kills=0, quests=0, boosted=0.0)
        self.setups = {}
        self.kill_sizes = deque(maxlen=20)
        self.odd = 0
        self.level_up_at = None

    def gain(self, level, exp):
        _, l0, e0 = self.last
        if level < l0:
            return -1
        return sum(self.data.need(i) for i in range(l0, level)) - e0 + exp

    def feed(self, t, level, exp, boosted=False, boost_left=None, typed=False):
        if self.last is None:
            self.first, self.began = (level, exp), t
            self.last = (t, level, exp)
            self.boosted, self.boost_left = boosted, boost_left or 0
            return 0
        got = self.gain(level, exp)
        if got < 0 or level > self.last[1] + 25:     # a misread, or another account: believe it only if it persists
            self.odd += 1
            if self.odd >= 8:
                kept = self.setups
                self.reset()
                self.setups = kept
                return self.feed(t, level, exp, boosted, boost_left)
            return 0
        self.odd = 0
        dt = t - self.last[0]
        secret = level > self.last[1] and exp == self.last[2]      # levels without EXP: an Island Secret, not farming
        if secret or self.last[1] >= self.data.lv["grind_cap"]:
            got = 0
        elif not typed and self.last[1] > 135 and level >= self.last[1] + 5:     # no reward gives 5 levels: a secret and a kill at once
            got = max(sum(map(self.data.need, range(self.last[1] + 5, level))) + exp - self.last[2], 0)
        if boosted and boost_left is None:                         # the timer was hidden: count down from the last one
            boost_left = max(self.boost_left - dt, 0)
        doubled = 1.0 if boosted else min(self.boost_left, dt) / dt if self.boosted and dt > 0 else 0.0
        if level > self.last[1]:
            self.level_up_at = t
        self.last = (t, level, exp)
        self.boosted, self.boost_left = boosted, boost_left or 0
        if dt > AWAY or dt <= 0:                     # away or covered: count neither the time nor the EXP
            return 0
        base = got / (1 + doubled)
        kills = quests = 0
        if got:
            if base >= self.data.quest_floor(self.last[1]):
                quests = 1
            elif not typed:
                self.kill_sizes.append(base)
                kills = max(round(base / self.usual_kill()), 1)     # several enemies can fall between two looks
        self.steps.append((dt, got, base, kills, quests))
        for i, v in enumerate((dt, got, base, kills)):
            self.window[i] += v
        while self.steps and self.window[0] - self.steps[0][0] > WINDOW:
            for i, v in enumerate(self.steps.popleft()[:4]):
                self.window[i] -= v
        s = self.setups.setdefault(self.setup, dict(seconds=0.0, base=0.0, kills=0))
        for box in (self.total, s):
            box["seconds"] += dt
            box["base"] += base
            box["kills"] += kills
        self.total["exp"] += got
        self.total["quests"] += quests
        self.total["boosted"] += dt if boosted else 0
        return got

    @property
    def ready(self):
        return self.window[0] >= WARMUP

    def usual_kill(self):
        """EXP of one kill: a low value of the recent gains, because the high ones are often two kills at once."""
        return sorted(self.kill_sizes)[len(self.kill_sizes) // 4]

    def quest_worth(self, reward):
        """How many of your usual kills the quest reward equals, if no reward came in for five minutes of play."""
        if self.window[0] < 300 or not self.kill_sizes or sum(s[4] for s in self.steps):
            return None
        n = round(reward / self.usual_kill())
        return n if n >= 5 else None

    def rate(self):
        """EXP per hour right now, as the game pays it (boost included)."""
        return self.window[1] / self.window[0] * 3600 if self.ready else None

    def base_rate(self):
        return self.window[2] / self.window[0] if self.ready and self.window[1] else 0      # no EXP: not its rounding error

    def eta(self, target):
        """Seconds until target level, allowing for the 2x boost running out."""
        if not self.last or not self.ready:
            return None
        return seconds_for(self.data.to_go(self.last[1], self.last[2], target), self.base_rate(),
                           self.boost_left if self.boosted else 0)

    def levels_per_hour(self):
        """Levels the next hour should bring at the current speed."""
        if not self.last or not self.ready:
            return None
        rate, boost = self.base_rate(), min(self.boost_left, 3600) if self.boosted else 0
        pot, level, exp = rate * (3600 + boost), self.last[1], self.last[2]
        done = 0.0
        while level < self.data.lv["grind_cap"]:
            miss = self.data.need(level) - exp
            if pot < miss:
                return done + pot / self.data.need(level)
            pot -= miss
            done += miss / self.data.need(level)
            level, exp = level + 1, 0
        return done

    def record(self):
        if not self.last or self.total["seconds"] < 1:
            return None
        return dict(self.total, began=self.began, ended=self.last[0], level_from=self.first[0], level_to=self.last[1],
                    exp_from=self.first[1], exp_to=self.last[2], setups=self.setups)


def check_events(events, dealer):
    """Says what is wrong with a hand-edited event, by name, before it can stop the overlay later on."""
    number = lambda n: type(n) in (int, float) and math.isfinite(n)
    pair = lambda v, least: isinstance(v, list) and len(v) == 2 and all(map(number, v)) and least <= v[0] <= v[1]
    for e in events:
        good = (all(isinstance(e.get(k), str) for k in ("name", "where", "note")) and e.get("clock") in ("utc", "server", "date")
                and number(e.get("stay")) and e["stay"] > 0
                and all(isinstance(e[k], datetime) for k in ("at", "until") if k in e)
                and (pair(e["every"], 1) if "every" in e else e["clock"] != "utc")
                and all(pair(e[k], 0) for k in ("after", "new_server") if k in e)
                and all(number(e[k]) and e[k] >= (k == "weekend") for k in ("first", "weekend") if k in e)
                and ("at" in e or e["clock"] != "date"))
        if not good:
            raise ValueError(f"The event \"{e.get('name', 'without a name')}\" has a missing or wrong value.")
    if dealer not in [e["name"] for e in events]:
        raise ValueError(f"There is no event called \"{dealer}\", which the Triple Katana page needs.")


def weekend(event, now):
    """Does this event run at its weekend pace at that time? shortcut: UTC days, change if the game turns out to use another zone"""
    return "weekend" in event and time.gmtime(now).tm_wday >= 5


def next_start(event, mark, now):
    """(earliest, latest) start of the event now running or coming next, or None if nothing useful is known.

    mark: [earliest, latest] start of one occurrence the player saw, for events that run on the server's own clock.
    """
    stay = event["stay"] * 60
    if event["clock"] == "date":
        at = event["at"].timestamp()
        return (at, at) if now < at + stay else None
    low, high = (m * 60 for m in event.get("every", (0, 0)))
    if event["clock"] == "utc":
        start = (now - event.get("first", 0) * 60) // low * low + event.get("first", 0) * 60
        start += 0 if now < start + stay else low
        return (start, start) if "until" not in event or start < event["until"].timestamp() else None
    if not mark or now - mark[1] > 12 * 3600:    # nobody stays on one server that long
        return None
    first, last = mark
    while now >= last + stay:
        if not low:
            return None
        if "weekend" in event:
            low = high = (event["weekend"] if weekend(event, last) else event["every"][0]) * 60
        first, last = first + low, last + high
        if last - first >= low:                  # missed so often that it could be any time: say nothing
            return None
    return first, last


def narrow(old, new):
    """Two clues about the same arrival: keep the part both allow. If they disagree, the newer one counts."""
    if old and max(old[0], new[0]) <= min(old[1], new[1]):
        return [max(old[0], new[0]), min(old[1], new[1])]
    return list(new)


def countdown(event, start, now):
    """(text, state) for the panel. state: idle, wait, soon (five minutes or less) or now."""
    if start is None:
        return "not set" if event["clock"] == "server" else "over", "idle"
    first, last = start
    if now >= last and last - first > event["stay"] * 60:     # he may have come and gone before the latest time
        return "may be here", "now"
    if now >= last:
        return "now, " + ("up to " if last - first >= 120 else "") + brief(last + event["stay"] * 60 - now), "now"
    if last - first < 120:
        return brief(last - now), "soon" if last - now <= 300 else "wait"
    if now >= first:
        return "within " + brief(last - now), "soon"
    return f"{brief(first - now)} - {brief(last - now)}", "soon" if first - now <= 300 else "wait"


def brief(seconds):
    s = max(math.ceil(seconds), 0)
    if s < 600:
        return f"{s // 60}:{s % 60:02d}"
    m = math.ceil(s / 60)
    return f"{m}m" if m < 60 else f"{m // 60}h {m % 60:02d}m" if m < 2880 else f"{m // 1440}d {m % 1440 // 60}h"


def katana(ttk, have):
    """(what to do next, Beli still to pay) for True Triple Katana. have: mastery per sword bought."""
    missing = [s for s in ttk["swords"] if s not in have]
    weak = [s for s in ttk["swords"] if have.get(s, ttk["mastery"]) < ttk["mastery"]]
    pay = ttk["price"] * (len(missing) + 1)
    if missing:
        say = f"Buy {' and '.join(filter(None, (', '.join(missing[:-1]), missing[-1])))} from the Legendary Sword Dealer."
        if weak:
            say += f" Until he comes, train {weak[0]} to {ttk['mastery']} mastery."
    elif weak:
        say = f"Train {weak[0]}: {have[weak[0]]} of {ttk['mastery']} mastery."
    else:
        say = ttk["last_step"]
    return say, pay


def load(name, default):
    """A saved file, or default. A damaged file is set aside as .bad instead of being overwritten later."""
    try:
        got = json.loads((STORE / name).read_text())
        if isinstance(got, type(default)):
            return got
    except OSError:
        return default
    except ValueError:
        pass
    (STORE / name).replace(STORE / (name + ".bad"))
    return default


def save(name, value):
    STORE.mkdir(parents=True, exist_ok=True)
    tmp = STORE / (name + ".new")
    tmp.write_text(json.dumps(value, indent=1))
    tmp.replace(STORE / name)


def keep_session(history, record):
    """Adds the running session to the history, or updates it if it is already there."""
    if record and record["seconds"] >= WARMUP:
        if history and history[-1]["began"] == record["began"]:
            history[-1] = record
        else:
            history.append(record)
    return history


def days(history):
    """One line per day, newest first: speed is without the 2x boost, so boosted and normal days compare fairly."""
    out = {}
    for s in history:
        d = out.setdefault(time.strftime("%Y-%m-%d", time.localtime(s["began"])),
                           dict(seconds=0, exp=0, base=0, kills=0, quests=0, levels=0))
        for k in ("seconds", "exp", "base", "kills", "quests"):
            d[k] += s[k]
        d["levels"] += s["level_to"] - s["level_from"]
    return [dict(v, day=k, speed=v["base"] / v["seconds"] * 3600) for k, v in sorted(out.items(), reverse=True)]


def short(n):
    for cut, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= cut * 0.9995:
            return f"{n / cut:.{2 if n < 10 * cut else 1}f}{unit}"
    return f"{n:.0f}"


def clock(seconds):
    if seconds is None:
        return "…"
    if seconds < 60:
        return "under 1 min"
    m = round(seconds / 60)
    if m < 60:
        return f"{m} min"
    if m < 48 * 60:
        return f"{m // 60} h {m % 60:02d} min"
    return f"{m / 60:,.0f} hours"
