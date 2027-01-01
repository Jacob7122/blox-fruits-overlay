"""Checks event countdowns and the katana steps. Run: python3 tests/test_timers.py"""
import calendar, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core
d = core.GameData(); E = {e["name"]: e for e in d.events}; M = 60; H = 3600
at = lambda *a: calendar.timegm((*a, 0, 0, 0))
t = at(2026, 12, 30, 13, 0)                       # a Wednesday, 13:00 UTC
go = lambda n, mark, now: core.next_start(E[n], mark, now)
say = lambda n, mark, now: core.countdown(E[n], go(n, mark, now), now)
assert say("Fruit stock", None, t) == ("3h 00m", "wait") and say("Fruit stock", None, t + 3 * H)[1] == "now" and say("Fruit stock", None, t + 3 * H - 60) == ("1:00", "soon"); print("ok   the fruit stock changes at 16:00 UTC")
assert say("Free fruit", None, t) == ("now, 5:00", "now") and say("Free fruit", None, t + H)[0] == "3h 00m" and go("Free fruit", None, at(2027, 1, 4, 2, 0)) is None and go("Free fruit", None, at(2027, 1, 4, 0, 0))[0] == at(2027, 1, 4, 1, 0); print("ok   Christmas events stop on January 4")
assert say("Christmas ends", None, at(2027, 1, 5, 0, 0)) == ("over", "idle") and say("Sword dealer", None, t) == ("not set", "idle"); print("ok   over and not set are told apart")
m = [t, t]
assert say("Sword dealer", m, t + 10 * M) == ("now, 5:00", "now") and say("Sword dealer", m, t + 15 * M) == ("4h 45m - 5h 15m", "wait") and say("Sword dealer", m, t + 310 * M) == ("within 20m", "soon"); print("ok   the dealer stays 15 minutes, then the next visit is a range")
assert go("Sword dealer", m, t + 400 * H) is None; print("ok   an old mark stops guessing")
assert go("Fruit spawn", m, t + 30 * M) == (t + H, t + H); s = at(2027, 1, 2, 12, 0); assert go("Fruit spawn", [s, s], s + 30 * M)[0] == s + 45 * M; print("ok   fruit: 60 minutes, 45 on weekends")
k = [t + 8.75 * M, t + 10 * M]; assert say("Elite pirate", k, t)[1] == "wait" and say("Elite pirate", k, t + 11 * M)[1] == "now" and go("Elite pirate", k, t + 41 * M) is None; print("ok   the elite pirate timer runs once")
assert core.narrow([0, 100], [50, 200]) == [50, 100] and core.narrow([0, 10], [50, 60]) == [50, 60] and core.narrow(None, (1, 2)) == [1, 2]; print("ok   two Manager answers narrow the time down")
for h in d.hints:
    lo, hi = (t + x * M for x in h["minutes"]); assert lo <= hi and go("Sword dealer", [lo, hi], t), h
assert say("Sword dealer", [t - 45 * M, t - 15 * M], t)[1] == "wait"; print("ok   every Manager answer gives a timer")
f = core.katana
assert f(d.ttk, {})[1] == 8_000_000 and "Buy Oroshi and Saishi" in f(d.ttk, {"Shizu": 10})[0] and "train Shizu" in f(d.ttk, {"Shizu": 10})[0]
assert f(d.ttk, dict(Shizu=300, Oroshi=299, Saishi=300)) == ("Train Oroshi: 299 of 300 mastery.", 2_000_000) and "Mysterious Man" in f(d.ttk, dict.fromkeys(d.ttk["swords"], 300))[0]; print("ok   katana steps and price")
assert [core.brief(x) for x in (0, 599.2, 601, 3599, 3600, 200000)] == ["0:00", "10m", "11m", "1h 00m", "1h 00m", "2d 7h"], [core.brief(x) for x in (0, 599.2, 601, 3599, 3600, 200000)]; print("ok   short times")
import themes; assert all(g["theme"] in themes.THEMES and g["needs"] and " " not in g["page"] for g in d.guides); print(f"ok   {len(d.guides)} guides have a page and a border")
assert go("Fruit spawn", m, t + 13 * H) is None; print("ok   a timer from an old server ends")
fri = at(2027, 1, 1, 23, 10); assert go("Fruit spawn", [fri, fri], fri + 50 * M)[0] == fri + H and go("Fruit spawn", [fri, fri], fri + 85 * M)[0] == fri + 105 * M; print("ok   the weekend starts at midnight, not an hour early")
assert say("Sword dealer", m, t + 331 * M) == ("may be here", "now"); print("ok   a wide guess never claims he is here")
import copy
for change in (dict(every=240), dict(every=[0, 0]), dict(stay=None), dict(until="soon"), dict(name=3)):
    bad = copy.deepcopy(d.events); next(e for e in bad if e["clock"] == "utc").update(change)
    try: core.check_events(bad, d.ttk["dealer"])
    except ValueError: continue
    raise SystemExit(f"accepted {change}")
print("ok   a wrong event is named, not a crash")
assert say("Sword dealer", [t - 15 * M, t], t) == ("now, up to 15m", "now"); print("ok   a dealer seen at an unknown moment stays up to 15 minutes")
