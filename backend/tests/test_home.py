"""Home (023): what is in Today and This week, and moving items between them."""
import datetime as dt

from app import fixtures, home

TODAY = fixtures.TODAY                      # Saturday Nov 28, 2026
MON = dt.date(2026, 11, 23)


def build(env, today=TODAY):
    return home.build(env.con, env.uid, env.mid, today, "America/New_York", {"orcanos.test"}, fixtures.ME)


def task(env, title, prio, due=None, status="Open"):
    env.con.execute("INSERT INTO tasks(user_id,title,priority,due_date,status,dedup_key) VALUES (?,?,?,?,?,?)",
                    (env.uid, title, prio, due, status, title))


def plan(env, gid, when, today=TODAY):
    return home.set_plan(env.con, env.uid, env.mid, gid, when, today, env.now_ms)


def test_week_is_sunday_to_saturday():
    assert home.week_end(dt.date(2026, 11, 29)) == dt.date(2026, 12, 5)      # Sunday
    assert home.week_end(MON) == home.week_end(TODAY) == TODAY


def test_tasks_in_today_and_week(env):
    for t in [("crit", "P1"), ("late", "P3", "2026-11-20"), ("thu", "P2", "2026-11-26"), ("next", "P1", "2026-12-20"),
              ("routine", "P2"), ("done", "P1", None, "Done"), ("wait", "P1", None, "Waiting")]:
        task(env, *t)
    d = build(env, MON)
    assert {k["title"]: k["bucket"] for k in d["tasks"]} == {"crit": "today", "late": "today", "thu": "week", "wait": "today"}
    assert d["later_critical"] == 1


def test_reminders_this_week_open_windows_and_no_double_with_tasks(env):
    def rem(title, a, b=None, status="open", task_id=None):
        env.con.execute("INSERT INTO reminders(user_id,title,start_date,end_date,source,status,task_id) VALUES (?,?,?,?,'manual',?,?)",
                        (env.uid, title, a, b, status, task_id))
    task(env, "T", "P1")
    tid = env.con.execute("SELECT id FROM tasks WHERE title='T'").fetchone()[0]
    rem("running", "2026-11-20", "2026-11-24"); rem("wed", "2026-11-25"); rem("next week", "2026-11-30")
    rem("passed", "2026-11-20"); rem("done", "2026-11-25", status="done"); rem("as task", "2026-11-25", task_id=tid)
    got = {r["title"]: r["bucket"] for r in build(env, MON)["reminders"]}
    assert got == {"running": "today", "wed": "week"}


def test_important_emails_and_moving_them(env):
    e = build(env)["emails"]
    assert e and all(x["priority"] == "P1" or x["vip"] or x["star"] for x in e)
    gid = next(x for x in e if x["priority"] == "P1")["gmail_thread_id"]
    find = lambda today=TODAY: next((x for x in build(env, today)["emails"] if x["gmail_thread_id"] == gid), None)  # noqa: E731
    assert find()["bucket"] == "today" and not find()["planned"]
    sunday = TODAY + dt.timedelta(days=1)
    assert plan(env, gid, "week", sunday)["plan"] == "week"
    assert find(sunday)["bucket"] == "week"
    assert find(sunday + dt.timedelta(days=6))["bucket"] == "today"          # the week's last day
    assert find(sunday + dt.timedelta(days=20))["bucket"] == "today"         # not done: never falls off
    plan(env, gid, "remove")
    assert find() is None
    env.con.execute("UPDATE threads SET latest_message_id='newer' WHERE gmail_thread_id=?", (gid,))
    assert find()                                                            # a newer email brings it back
    plan(env, gid, "auto")
    assert find() and not find()["planned"]


def test_any_conversation_can_be_planned_until_i_reply(env):
    have = {x["gmail_thread_id"] for x in build(env)["emails"]}
    r = next(r for r in env.con.execute(
        "SELECT t.id, t.gmail_thread_id g FROM threads t WHERE t.excluded IS NULL AND NOT EXISTS (SELECT 1 FROM message_labels l "
        "JOIN messages m ON m.id=l.message_id WHERE m.thread_id=t.id AND l.label_id=?)", (fixtures.HANDLED,)) if r["g"] not in have)
    plan(env, r["g"], "today")
    assert r["g"] in {x["gmail_thread_id"] for x in build(env)["emails"]}
    env.con.execute("UPDATE messages SET direction='out', internal_ms=? WHERE id=(SELECT id FROM messages WHERE thread_id=? AND "
                    "direction!='draft' ORDER BY internal_ms DESC LIMIT 1)", (env.now_ms + 1, r["id"]))
    assert r["g"] not in {x["gmail_thread_id"] for x in build(env)["emails"]}


def test_email_with_a_task_on_home_is_listed_once(env):
    gid = build(env)["emails"][0]["gmail_thread_id"]
    env.con.execute("INSERT INTO tasks(user_id,title,priority,thread_id) SELECT ?,'x','P1',id FROM threads WHERE gmail_thread_id=?",
                    (env.uid, gid))
    d = build(env)
    assert gid not in {x["gmail_thread_id"] for x in d["emails"]} and gid in {k["gmail_thread_id"] for k in d["tasks"]}


def test_handling_never_touches_gmail_state(env):
    before = env.con.execute("SELECT group_concat(message_id||label_id) FROM message_labels").fetchone()[0]
    gid = build(env)["emails"][0]["gmail_thread_id"]
    for w in ("today", "week", "remove", "auto"):
        plan(env, gid, w)
    assert env.con.execute("SELECT group_concat(message_id||label_id) FROM message_labels").fetchone()[0] == before


def test_stats_for_the_charts(env):
    task(env, "late", "P1", "2026-11-20"); task(env, "mon", "P2", "2026-11-30"); task(env, "far", "P3", "2026-12-30")
    task(env, "old done", "P1", None, "Done")
    tid = env.con.execute("SELECT id FROM tasks WHERE title='mon'").fetchone()[0]
    env.con.execute("DELETE FROM reminders")
    for title, a, b, t in (("window", "2026-11-25", "2026-12-01", None), ("mon", "2026-11-30", None, tid), ("wed", "2026-12-02", None, None)):
        env.con.execute("INSERT INTO reminders(user_id,title,start_date,end_date,source,task_id) VALUES (?,?,?,?,'manual',?)",
                        (env.uid, title, a, b, t))
    s = home.stats(env.con, env.uid, env.mid, TODAY, "America/New_York", fixtures.ME)
    assert s["open_tasks"] == {"P1": 1, "P2": 1, "P3": 1} and s["overdue"] == 1
    assert [(a["day"][-2:], a["tasks"], a["reminders"]) for a in s["ahead"] if a["tasks"] or a["reminders"]] == \
        [("28", 0, 1), ("30", 1, 0), ("02", 0, 1)]                          # a reminder made into a task counts once
    assert len(s["mail"]) == 14 and s["mail"][-1]["day"] == "2026-11-28"
    lo, hi = home.review.day_window(dt.date(2026, 11, 15), "America/New_York")[0], home.review.day_window(TODAY, "America/New_York")[1]
    n = dict(env.con.execute("SELECT m.direction, COUNT(*) FROM messages m JOIN threads t ON t.id=m.thread_id WHERE t.excluded IS NULL "
                             "AND m.internal_ms>=? AND m.internal_ms<? GROUP BY 1", (lo, hi)).fetchall())
    assert sum(x["in"] for x in s["mail"]) == n.get("in", 0) and sum(x["out"] for x in s["mail"]) == n.get("out", 0)


def test_reply_time_is_the_median_of_my_replies(env):
    env.con.execute("UPDATE messages SET direction='in' WHERE direction='out'")
    t = env.con.execute("SELECT id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    H = 3_600_000
    for i, (way, ago) in enumerate([("in", 30), ("out", 26), ("out", 25), ("in", 20), ("out", 18)]):   # 4 h, (follow-up), 2 h
        env.con.execute("INSERT INTO messages(mailbox_id,gmail_message_id,thread_id,internal_ms,direction) VALUES (?,?,?,?,?)",
                        (env.mid, f"x{i}", t, env.now_ms - ago * H, way))
    env.con.execute("UPDATE threads SET latest_ms=? WHERE id=?", (env.now_ms - 18 * H, t))
    s = home.stats(env.con, env.uid, env.mid, TODAY, "America/New_York", fixtures.ME)
    assert s["reply_h"] == 3 and s["reply_prev_h"] is None


def test_momentum_counts_tasks_and_waiting_mail_once(env):
    TZ = "America/New_York"
    m = home.momentum(env.con, env.uid, env.mid, TODAY, TZ, days=30)
    assert len(m["days"]) == 30 and m["days"][-1]["day"] == TODAY.isoformat()
    base = m["days"][-1]["open"]
    assert all(d["open"] >= 0 and d["new"] >= 0 and d["closed"] >= 0 for d in m["days"])
    # A task on a conversation already waiting for me replaces it: the count does not change
    waiting = env.con.execute("SELECT t.id FROM threads t JOIN messages m ON m.thread_id=t.id AND m.direction='in' AND m.is_bulk=0 "
                              "JOIN message_labels l ON l.message_id=m.id AND l.label_id='INBOX' WHERE t.excluded IS NULL "
                              "AND NOT EXISTS (SELECT 1 FROM messages o WHERE o.thread_id=t.id AND o.direction='out' "
                              "AND o.internal_ms>m.internal_ms) AND m.internal_ms=(SELECT MAX(internal_ms) FROM messages x "
                              "WHERE x.thread_id=t.id AND x.direction='in') LIMIT 1").fetchone()[0]
    env.con.execute("INSERT INTO tasks(user_id,thread_id,title,priority,dedup_key,created_at) VALUES (?,?,'T','P2','t','2026-11-27T12:00:00Z')",
                    (env.uid, waiting))
    after = home.momentum(env.con, env.uid, env.mid, TODAY, TZ, days=30)["days"]
    assert after[-1]["open"] == base
    # A task without a conversation adds one; done today closes it
    task(env, "solo", "P3")
    env.con.execute("UPDATE tasks SET created_at='2026-11-20T12:00:00Z' WHERE title='solo'")
    mid = home.momentum(env.con, env.uid, env.mid, TODAY, TZ, days=30)["days"]
    assert mid[-1]["open"] == base + 1
    env.con.execute("UPDATE tasks SET status='Done', updated_at='2026-11-28T15:00:00Z' WHERE title='solo'")
    last = home.momentum(env.con, env.uid, env.mid, TODAY, TZ, days=30)["days"]
    assert last[-1]["open"] == base and last[-2]["open"] == mid[-2]["open"] and last[-1]["closed"] >= 1


def test_momentum_new_mail_after_handled_opens_a_new_item(env):
    TZ, H = "America/New_York", 3_600_000
    env.con.execute("UPDATE threads SET excluded=1")                       # one clean conversation only
    t = env.con.execute("INSERT INTO threads(mailbox_id,gmail_thread_id) VALUES (?,'mom')", (env.mid,)).lastrowid
    noon = int(dt.datetime(2026, 11, 20, 12, tzinfo=dt.timezone.utc).timestamp() * 1000)

    def mail(i, day):
        m = env.con.execute("INSERT INTO messages(mailbox_id,gmail_message_id,thread_id,internal_ms,direction) VALUES (?,?,?,?,'in')",
                            (env.mid, f"mom{i}", t, noon + day * 24 * H)).lastrowid
        env.con.execute("INSERT INTO message_labels(message_id,label_id) VALUES (?,'INBOX')", (m,))
    mail(1, 0)                                                               # Nov 20: a person writes
    b = env.con.execute("INSERT INTO action_batches(mailbox_id,idempotency_key,confirm_hash,actor) VALUES (?,'k','h','me')",
                        (env.mid,)).lastrowid
    env.con.execute("INSERT INTO action_items(batch_id,thread_id,action,target_ids,expected_revision,expected_latest_id,result,"
                    "finished_at) VALUES (?,?,'handled','[]','r','x','done','2026-11-22T12:00:00Z')", (b, t))   # Nov 22: Handled
    mail(2, 4)                                                               # Nov 24: they write again
    d = {x["day"][-2:]: x for x in home.momentum(env.con, env.uid, env.mid, TODAY, TZ, days=30)["days"]}
    assert (d["20"]["new"], d["22"]["closed"], d["23"]["open"]) == (1, 1, 0)
    assert (d["24"]["new"], d["28"]["open"]) == (1, 1)                       # a new open item, still waiting
