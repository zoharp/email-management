"""D42: a rule change re-checks all saved mail — no full re-scan. Kept -> junk is local; junk -> kept reads only
those conversations again from Gmail (read-only), because they were saved without their text."""
from app import review
from app.playbook import Rules
from app.sync import apply_rules
from app.syncjob import SyncJob


def _rule(env, mt, pat, tr):
    env.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment) VALUES (?,?,?,?)",
                    (env.uid, mt, pat, tr))


def _thread(env, gid):
    return env.con.execute("SELECT id, excluded FROM threads WHERE gmail_thread_id=?", (gid,)).fetchone()


def _bodies(env, gid):
    return env.con.execute("SELECT COUNT(*) FROM messages m JOIN threads t ON t.id=m.thread_id "
                           "WHERE t.gmail_thread_id=? AND m.body_text IS NOT NULL", (gid,)).fetchone()[0]


def test_keep_rule_brings_junk_back_with_its_text(env):
    assert _thread(env, "t-news39")[1] == "promo" and _bodies(env, "t-news39") == 0
    _rule(env, "domain", "medtechweekly.test", "keep")
    s = apply_rules(env.con, env.gm, env.mid, env.uid, env.me)
    assert _thread(env, "t-news39")[1] is None and _bodies(env, "t-news39") > 0
    assert s["refetched"] == s["to_kept"] >= 40
    assert _thread(env, "t-bill11")[1] == "auto"            # other senders untouched, not read again


def test_junk_rule_is_local_and_reversible(env):
    gets = []
    real = env.gm.get_thread
    env.gm.get_thread = lambda tid: gets.append(tid) or real(tid)
    _rule(env, "email", "aubrey@northbeam-capital.test", "junk")
    s = apply_rules(env.con, env.gm, env.mid, env.uid, env.me)
    assert _thread(env, "t-opp-northbeam")[1] == "rule_junk" and s["to_junk"] == 1 and gets == []
    env.con.execute("DELETE FROM sender_rules WHERE pattern='aubrey@northbeam-capital.test'")
    apply_rules(env.con, env.gm, env.mid, env.uid, env.me)
    assert _thread(env, "t-opp-northbeam")[1] is None and gets == ["t-opp-northbeam"]


def test_replied_threads_never_become_junk(env):
    _rule(env, "domain", "haldensurgical.test", "junk")
    apply_rules(env.con, env.gm, env.mid, env.uid, env.me)
    replied = env.con.execute("SELECT COUNT(*) FROM threads t JOIN messages m ON m.thread_id=t.id AND m.direction='out' "
                              "WHERE t.excluded='rule_junk'").fetchone()[0]
    assert replied == 0


def test_review_keep_rule_beats_saved_junk_mark_without_a_pass(env):
    tid, ex = _thread(env, "t-news39")
    assert ex == "promo"
    _rule(env, "domain", "medtechweekly.test", "keep")
    newest = env.con.execute("SELECT gmail_message_id FROM messages WHERE thread_id=? ORDER BY internal_ms DESC", (tid,)).fetchone()[0]
    r = review.recommend(env.con, env.uid, env.mid, tid, [newest], Rules(env.con, env.uid), {"orcanos.test"})
    assert r["disposition"] != "trash"


def test_rules_job_runs_without_gmail(env):
    _rule(env, "email", "aubrey@northbeam-capital.test", "junk")
    job = SyncJob(lambda: env.con, lambda notify: (_ for _ in ()).throw(RuntimeError("Not connected to Google.")),
                  lambda: (env.mid, env.uid, env.me), own_con=False)
    assert job.start("rules", wait=True)
    assert job.state["error"] is None and job.state["last_result"]["kind"] == "rules"
    assert job.state["last_result"]["rules"]["to_junk"] == 1
