"""R227: a Gmail update reads the changed Inbox conversations of Review's period first, then the rest."""
from app.sync import inbox_first


class _Gm:
    def __init__(self, inbox, fail=False):
        self.inbox, self.fail, self.q = inbox, fail, None

    def iter_thread_ids(self, q):
        self.q = q
        if self.fail:
            raise RuntimeError("quota")
        return iter(self.inbox)


def test_inbox_of_the_period_first_then_newest_first():
    gm = _Gm(["t9", "t5", "zz"])                       # Gmail: Inbox, newest first; zz did not change
    ids, n = inbox_first(gm, ["t1", "t5", "t7", "t9"], 7)   # history order = oldest first
    assert ids == ["t9", "t5", "t7", "t1"] and n == 2
    assert gm.q.startswith("in:inbox after:")


def test_all_inbox_has_no_date_and_no_order_keeps_gmail_newest_first():
    gm = _Gm(["t1"])
    assert inbox_first(gm, ["t1", "t2"], None) == (["t1", "t2"], 1) and gm.q == "in:inbox"
    assert inbox_first(gm, ["t1", "t2"], False) == (["t2", "t1"], 0)


def test_a_failed_inbox_list_never_stops_the_update():
    errs = []
    assert inbox_first(_Gm([], fail=True), ["a", "b"], 0, lambda t, e: errs.append(t)) == (["b", "a"], 0)
    assert errs == ["inbox-first"]
