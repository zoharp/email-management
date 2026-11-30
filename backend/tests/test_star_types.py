"""Gmail star types (superstars) are shown by name instead of a plain "Starred"."""
from app import analysis


def test_star_type_replaces_starred():
    assert analysis.display_labels(["INBOX", "STARRED", "YELLOW_STAR", "Label_1"], {"Label_1": "Clients"}) == \
        ["Inbox", "Blue star", "Clients"]


def test_every_star_type_named_and_hidden_as_raw_id():
    for gid, name in analysis.STAR_TYPES.items():
        assert analysis.display_labels(["STARRED", gid], {}) == [name]
        assert analysis.HIDDEN_LABEL.match(gid)


def test_plain_star_and_no_star():
    assert analysis.star_types(["STARRED"]) == ["Starred"]
    assert analysis.display_labels(["STARRED"], {}) == ["Starred"]
    assert analysis.star_types(["INBOX"]) == []


def test_star_map_newest_starred_message_wins(env):
    con, box = env.con, env.mid
    before = analysis.star_map(con, box)
    t = con.execute("SELECT thread_id, count(*) n FROM messages WHERE mailbox_id=? AND direction!='draft' GROUP BY thread_id "
                    "ORDER BY n DESC LIMIT 1", (box,)).fetchone()
    gid = con.execute("SELECT gmail_thread_id FROM threads WHERE id=?", (t["thread_id"],)).fetchone()[0]
    assert t["n"] > 1 and gid not in before
    ids = [r[0] for r in con.execute("SELECT id FROM messages WHERE thread_id=? AND direction!='draft' ORDER BY internal_ms",
                                     (t["thread_id"],))]
    for mid, labels in ((ids[0], ("STARRED", "RED_CIRCLE")), (ids[-1], ("STARRED", "GREEN_CIRCLE"))):
        con.executemany("INSERT OR IGNORE INTO message_labels(message_id,label_id) VALUES (?,?)", [(mid, x) for x in labels])
    assert analysis.star_map(con, box) == {**before, gid: "Green check"}
    con.execute("DELETE FROM message_labels WHERE message_id=? AND label_id IN ('STARRED','GREEN_CIRCLE')", (ids[-1],))
    assert analysis.star_map(con, box)[gid] == "Red bang"


def test_ids_seen_in_real_gmail():
    """Label id -> the icon Gmail shows for it (compared with a Gmail screenshot, 2026-11-29)."""
    seen = {"YELLOW_STAR": "Blue star", "RED_CIRCLE": "Red bang", "PURPLE_CIRCLE": "Purple question"}
    for gid, name in seen.items():
        assert analysis.star_types(["INBOX", "STARRED", gid]) == [name]
