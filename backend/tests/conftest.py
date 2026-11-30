import datetime as dt
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("EMBED_MODEL", "hash")   # search by meaning without the model download
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import fixtures, playbook  # noqa: E402
from app.db import connect  # noqa: E402
from app.sync import ensure_mailbox, ensure_user, run_sync, seed_orgs  # noqa: E402

TZ = "America/New_York"
INTERNAL = {"orcanos.test"}
QUERY = "after:2026/01/01 -in:spam -in:trash"


class Env:
    def __init__(self):
        self.con = connect(":memory:")
        self.gm = fixtures.build()
        self.uid = ensure_user(self.con, fixtures.ME)
        self.mid = ensure_mailbox(self.con, self.uid, fixtures.ME, "fake", TZ)
        seed_orgs(self.con, self.uid, fixtures.ORG_SEED)
        playbook.seed(self.con, self.uid)
        self.me = [fixtures.ME]

    def sync(self):
        return run_sync(self.con, self.gm, self.mid, self.uid, self.me, QUERY)

    @property
    def now_ms(self):
        return int(dt.datetime(2026, 11, 28, 12, tzinfo=fixtures.ET).timestamp() * 1000)


@pytest.fixture
def env():
    e = Env()
    e.sync()
    return e


@pytest.fixture
def raw_env():
    return Env()
