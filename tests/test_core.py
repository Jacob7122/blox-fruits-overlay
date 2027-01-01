"""Checks the speed and time maths with made-up play sessions. Run: python3 tests/test_core.py"""
import sys, os, tempfile
from pathlib import Path
os.environ["BLOX_OVERLAY_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import *
D = GameData(); near = lambda a, b, tol=0.01: abs(a - b) <= tol * abs(b)
def play(tr, t, lv, exp, secs, per, every, boosted=False, left=None, dt=1):
    for i in range(1, secs + 1):
        t += dt
        if i % every == 0:
            exp += per
            while exp >= D.need(lv): exp -= D.need(lv); lv += 1
        tr.feed(t, lv, exp, boosted, None if left is None else max(left - i, 0))
    return t, lv, exp
def test_need(): assert D.need(368) == 1594054 and len(D.levels_by_need) == 3000
def test_two_quests_at_one_level(): assert D.route(2674)[2]["enemy"] == D.route(2675)[0]["enemy"] == "High Disciple" and D.route(2700)[0]["enemy"] == "Grand Devotee" and D.route(3000)[2] is None


def test_secret_and_kill_in_one_look():
    for lv, exp, want in ((377, 512655, 12655), (378, 5000, D.need(377) - 500000 + 5000)):
        tr = Tracker(D); tr.feed(0, 372, 500000); tr.feed(1, lv, exp); assert tr.total["exp"] == want, tr.total
def test_idle_after_boost():
    tr = Tracker(D); tr.feed(0, 368, 0, True, 100); t, lv, exp = play(tr, 0, 368, 0, 300, 20001, 7, True, 100)
    tr.window[2] = 1e-9; tr.window[1] = 0; assert tr.ready and tr.base_rate() == 0


def test_published_total(): assert sum(D.need(i) for i in range(2800, 2805)) == 849526797 and len(D.quests) == 115
def test_to_go():
    assert D.to_go(368, 391149, 369) == 1202905
    assert D.to_go(368, 100, 370) == D.need(368) + D.need(369) - 100 and D.to_go(400, 0, 300) == 0
def test_steady():      # 10,000 EXP every 5 s = 7.2M per hour, across level-ups
    tr = Tracker(D); tr.feed(0, 100, 0); t, lv, exp = play(tr, 0, 100, 0, 1200, 10000, 5)
    assert lv > 103 and near(tr.rate(), 7.2e6) and tr.total["exp"] == 2400000 and tr.total["kills"] == 240
    assert near(tr.eta(lv + 1), (D.need(lv) - exp) / 2000)
    assert near(tr.eta(150), D.to_go(lv, exp, 150) / 2000)
def test_levels_per_hour():   # simulate the next hour second by second and compare
    tr = Tracker(D); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 600, 20000, 5); said = tr.levels_per_hour()
    a = lv + exp / D.need(lv); _, l2, e2 = play(Tracker(D), t, lv, exp, 3600, 20000, 5); b = l2 + e2 / D.need(l2)
    assert near(said, b - a, 0.02), (said, b - a)
def test_warmup():
    tr = Tracker(D); tr.feed(0, 100, 0); play(tr, 0, 100, 0, 30, 100, 5); assert tr.rate() is None and tr.eta(101) is None
def test_away():        # one hour away must not drag the speed down or count
    tr = Tracker(D); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 300, 5000, 5)
    tr.feed(t + 3600, lv, exp + 50000); play(tr, t + 3600, lv, exp + 50000, 300, 5000, 5)
    assert near(tr.rate(), 3.6e6, .02) and tr.total["seconds"] == 600
def test_recent():      # faster now than earlier: "right now" shows only the last ten minutes
    tr = Tracker(D); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 1200, 5000, 5); play(tr, t, lv, exp, 700, 15000, 5)
    assert near(tr.rate(), 1.08e7, .02)
def test_boost():       # 2x for 100 more seconds, then normal speed
    assert seconds_for(1000, 10, 0) == 100 and seconds_for(1000, 10, 100) == 50 and seconds_for(3000, 10, 100) == 200
    tr = Tracker(D); tr.feed(0, 368, 0, True, 700); t, lv, exp = play(tr, 0, 368, 0, 600, 20000, 5, True, 700)
    assert near(tr.rate(), 1.44e7) and near(tr.base_rate(), 2000)
    assert near(tr.eta(400), 100 + (D.to_go(lv, exp, 400) - 4000 * 100) / 2000)
def test_misread():
    tr = Tracker(D); tr.feed(0, 368, 500000); tr.feed(1, 368, 300000); tr.feed(2, 2368, 5); tr.feed(3, 368, 520000)
    assert tr.total["exp"] == 20000 and tr.last[1:] == (368, 520000)
def test_other_account():
    tr = Tracker(D); tr.feed(0, 368, 5)
    for i in range(1, 12): tr.feed(i, 12, 50)
    assert tr.last[1] == 12 and tr.first[0] == 12
def test_quest():       # kills of 20,000, then a 2,000,000 quest reward that is worth more than a level
    tr = Tracker(D); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 60, 20000, 5)
    exp += 2000000
    while exp >= D.need(lv): exp -= D.need(lv); lv += 1
    tr.feed(t + 1, lv, exp); assert (tr.total["quests"], tr.total["kills"], tr.total["exp"]) == (1, 12, 2240000)
def test_quest_worth():
    tr = Tracker(D); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 310, 20000, 5); assert tr.quest_worth(2000000) == 100
    exp += 2000000
    while exp >= D.need(lv): exp -= D.need(lv); lv += 1
    tr.feed(t + 1, lv, exp); assert tr.quest_worth(2000000) is None
def test_first_gain_is_a_quest():
    tr = Tracker(D); tr.feed(0, 368, 0); tr.feed(1, 369, 2000000 - D.need(368)); assert (tr.total["quests"], tr.total["kills"]) == (1, 0)
def test_double_kills():      # every fourth look shows two kills at once
    tr = Tracker(D); tr.feed(0, 1000, 0); exp = true = 0
    for i in range(1, 401):
        n = 0 if i % 3 else 2 if i % 12 == 0 else 1; true += n; exp += n * 60000 + n * (i % 7) * 500; tr.feed(i, 1000, exp)
    assert near(tr.total["kills"], true, .03), (tr.total["kills"], true)
def test_secret_levels():     # five levels from a secret are not farming speed
    tr = Tracker(D); tr.feed(0, 1000, 500); t, lv, exp = play(tr, 0, 1000, 500, 300, 60000, 5); was = tr.total["exp"]
    tr.feed(t + 1, lv + 5, exp); assert tr.total["exp"] == was and tr.last[1] == lv + 5
    tr = Tracker(D); tr.feed(0, 2800, 0); tr.feed(1, 2805, 3); assert tr.total["exp"] == 0
def test_reset_keeps_setups():
    tr = Tracker(D, "A"); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 300, 5000, 5)
    for i in range(1, 10): tr.feed(t + i, 20, 5)
    assert tr.last[1] == 20 and tr.setups["A"]["seconds"] >= 300
def test_boost_edges():       # timer hidden, then the boost ends between two looks
    tr = Tracker(D); tr.feed(0, 368, 0, True, 100); tr.feed(10, 368, 1000, True, None); assert tr.boost_left == 90
    tr = Tracker(D); tr.feed(0, 368, 0, True, 5); tr.feed(10, 368, 3000, False); assert near(tr.total["base"], 2000)
def test_route():
    a, b, c = D.route(368); assert (a["enemy"], b["enemy"], c["enemy"], c["level"]) == ("Military Spy", "Magma General", "Fishman Warrior", 375)
    assert D.route(1)[0]["level"] == 1 and D.route(2900)[2] is None and D.route(375)[1] is None
def test_secrets():
    assert len(D.secrets) == 40 and len({s["name"] for s in D.secrets}) == 40 and {s["when"] for s in D.secrets} == {"any", "wait", "hour", "last"}
    where = {q["island"] for q in D.quests}; assert {s["island"] for s in D.secrets} - where == {"Middle Town"}
def test_stats():
    s, gap, wasted = D.advise("Fruit", dict(fruit=100, melee=200, defense=100, sword=30), 368)
    assert s == "fruit" and wasted == {"sword": 30}
    assert D.advise("Fruit", dict(fruit=3000, melee=100, defense=50), 2000)[0] == "defense"
def test_setups():
    tr = Tracker(D, "Ice"); tr.feed(0, 368, 0); t, lv, exp = play(tr, 0, 368, 0, 300, 5000, 5); tr.setup = "Sword"
    play(tr, t, lv, exp, 300, 5000, 10); i, s = tr.setups["Ice"], tr.setups["Sword"]
    assert i["seconds"] / i["kills"] == 5 and s["seconds"] / s["kills"] == 10
def test_history():
    tr = Tracker(D); tr.feed(1e9, 368, 0); t, lv, exp = play(tr, 1e9, 368, 0, 300, 5000, 5); h = keep_session([], tr.record())
    play(tr, t, lv, exp, 300, 5000, 5); h = keep_session(h, tr.record()); assert len(h) == 1 and h[0]["seconds"] == 600
    save("sessions.json", h); back = load("sessions.json", []); assert back[0]["exp"] == 600000
    b = dict(back[0], began=1e9 + 90000, base=1200000.0); d = days(back + [b]); assert len(d) == 2 and near(d[0]["speed"], 2 * d[1]["speed"])
def test_words():
    assert [short(x) for x in (950, 20643, 1594054, 143.8e9, 999960)] == ["950", "20.6K", "1.59M", "143.8B", "1.00M"]
    assert [clock(x) for x in (None, 30, 600, 7500, 400000)] == ["…", "under 1 min", "10 min", "2 h 05 min", "111 hours"]
bad = 0
for n, f in list(globals().items()):
    if n.startswith("test_"):
        try: f(); print("ok  ", n[5:])
        except Exception as e: bad += 1; print("FAIL", n[5:], repr(e))
sys.exit(bool(bad))
