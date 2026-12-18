"""R109: live mode gives every API thread its own SQLite connection (db.ThreadCon)."""
import threading

from app.db import ThreadCon, Tx


def test_each_thread_has_its_own_connection(tmp_path):
    con = ThreadCon(str(tmp_path / "t.db"))
    con.execute("CREATE TABLE IF NOT EXISTS t (x INTEGER)")
    seen = {}

    def work(i):
        with Tx(con):
            con.execute("INSERT INTO t VALUES (?)", (i,))
        seen[i] = id(con._get())

    ts = [threading.Thread(target=work, args=(i,)) for i in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(set(seen.values())) == 8                     # one connection per thread
    assert con.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 8   # every write committed
    assert con._get() is con._get()                         # same thread → same connection


def test_parallel_reads_while_a_thread_writes(tmp_path):
    con = ThreadCon(str(tmp_path / "t.db"))
    con.execute("CREATE TABLE IF NOT EXISTS t (x INTEGER)")
    errors = []

    def writer():
        for i in range(200):
            with Tx(con):
                con.execute("INSERT INTO t VALUES (?)", (i,))

    def reader():
        try:
            for _ in range(200):
                list(con.execute("SELECT x FROM t"))
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=writer)] + [threading.Thread(target=reader) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors
