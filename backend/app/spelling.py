"""Search spelling fixes (R232): words from the user's own mail, no Claude, nothing leaves the computer.

A word with few or no matches is compared with the words of the search index (`messages_fts_vocab`, 049):
candidates share letter trigrams, then the closest by edit distance (1 for short words, 2 for 8+ letters) wins,
more emails breaking ties. The word list is cached and rebuilt when the number of saved emails changes.
Hebrew: a leading ו / ה / ב / ל / מ / ש / כ is also tried without it (*ובדיקה* → *בדיקה*)."""
from collections import defaultdict
import re
import threading

MIN_DOCS = 2          # a word must be in 2+ emails to be offered (one-off typos in mail are not suggestions)
RARE = 2              # a typed word in fewer emails than this is checked
HEB_PREFIX = "והבלמשכ"
_cache = {"key": None, "count": {}, "tri": {}}
_lock = threading.Lock()


def _grams(w):
    w = f"#{w}#"
    return {w[i:i + 3] for i in range(len(w) - 2)}


def _load(con):
    key = con.execute("SELECT count(*), max(id) FROM messages").fetchone()
    key = (id(con), *key)
    with _lock:
        if _cache["key"] == key:
            return _cache
        count, tri = {}, defaultdict(list)
        for term, doc in con.execute("SELECT term, doc FROM messages_fts_vocab WHERE doc >= ?", (MIN_DOCS,)):
            if len(term) < 3 or len(term) > 30 or term.isdigit():
                continue
            count[term] = doc
            for g in _grams(term):
                tri[g].append(term)
        _cache.update(key=key, count=count, tri=dict(tri))
        return _cache


def distance(a, b, cap):
    """Damerau (swap) edit distance, stops early above cap."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > cap:
            return cap + 1
        prev2, prev = prev, cur
    return prev[-1]


def _cap(w):
    return 0 if len(w) < 4 else 1 if len(w) < 8 else 2


def fix(con, word):
    """The closest common word for a misspelled one, or None."""
    w = word.lower()
    cap = _cap(w)
    if not cap or not re.fullmatch(r"[^\W\d_]+", w):
        return None
    c = _load(con)
    if c["count"].get(w, 0) >= RARE or any(t.startswith(w) and c["count"][t] >= RARE for t in _starts(c, w)):
        return None
    grams = _grams(w)
    hits = defaultdict(int)
    for g in grams:
        for t in c["tri"].get(g, ()):
            hits[t] += 1
    need = max(1, len(grams) - 3 * cap - 1)
    best = None
    for t, n in hits.items():
        if n < need or abs(len(t) - len(w)) > cap:
            continue
        d = distance(w, t, cap)
        if d <= cap:
            k = (d, -c["count"][t])
            if best is None or k < best[0]:
                best = (k, t)
    return best[1] if best else None


def _starts(c, w):
    # words that start with w share its first trigram "#ab"
    return c["tri"].get(f"#{w[:2]}", ()) if len(w) >= 2 else ()


def hebrew_base(word):
    """*ובדיקה* → *בדיקה*: the word without a leading Hebrew prefix letter, or None."""
    if len(word) > 3 and word[0] in HEB_PREFIX and re.fullmatch(r"[\u0590-\u05FF]+", word):
        return word[1:]
    return None


def expand(con, terms):
    """{typed word: [extra words to search]} and {typed: fixed} for the Did you mean line."""
    extra, fixed = {}, {}
    for t in terms:
        more = []
        b = hebrew_base(t)
        if b:
            more.append(b)
        f = fix(con, t)
        if f and f != t.lower():
            more.append(f)
            fixed[t] = f
        if more:
            extra[t] = more
    return extra, fixed
