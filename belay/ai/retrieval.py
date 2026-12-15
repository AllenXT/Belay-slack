"""Hybrid retrieval over Belay messages: the "R" in RAG.

Two rankers run over the same messages and are merged with reciprocal rank
fusion (RRF):

* keyword: SQLite FTS5 with BM25 ranking. Always on, no setup.
* semantic: dense embeddings (Voyage AI) compared by cosine similarity.
  On only when VOYAGE_API_KEY is set; vectors are computed lazily the first
  time a message is in scope for a search and cached in message_embeddings.

RRF only looks at ranks, never at raw scores, so BM25 scores and cosine
similarities never have to be put on the same scale.
"""

import logging
import os
import re
from array import array
from pathlib import Path

logger = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).resolve().parent.parent / 'db' / '20261214T_ai_tables.sql'

# Words that carry no meaning for keyword search; dropping them keeps BM25 from
# rewarding messages for matching "the" or "what".
STOPWORDS = frozenset("""
a an and are as at be been but by can could did do does for from had has have how
i if in into is it its me my of on or our so than that the their them then there
these they this to was we were what when where which who whom why will with would
you your about any anyone anything all just know tell said say says
""".split())

RRF_K = 60            # standard constant from the RRF paper; damps the top ranks
CANDIDATES = 30       # how many hits each ranker contributes before fusion
MAX_EMBED_BACKFILL = 2000  # cap on messages embedded during one search
EMBED_BATCH = 128


def init_ai_schema(db):
    """Create the AI tables and (re)build the keyword index from `messages`."""
    db.executescript(SCHEMA_FILE.read_text())
    # 'rebuild' re-reads every row of the content table, so messages written
    # before this feature existed become searchable too. Cheap at chat scale.
    db.execute("INSERT INTO messages_fts(messages_fts) VALUES ('rebuild')")
    db.commit()


# ---------------------------------------------------------------- keyword

def keyword_terms(text):
    """Lower-cased content words of `text`, stopwords removed, order kept."""
    words = re.findall(r"[\w']+", text.lower())
    seen, terms = set(), []
    for w in words:
        w = w.strip("'")
        if len(w) < 2 or w in STOPWORDS or w in seen:
            continue
        seen.add(w)
        terms.append(w)
    return terms


def fts_query(text):
    """FTS5 MATCH expression: OR of quoted terms, or None if nothing to search.

    Quoting every term means user input can never be read as FTS5 syntax
    (NEAR, column filters, unbalanced quotes), so a stray '"' can't raise.
    """
    terms = keyword_terms(text)
    if not terms:
        return None
    return ' OR '.join('"{}"'.format(t.replace('"', '""')) for t in terms)


def keyword_search(db, text, channel_id=None, limit=CANDIDATES):
    """Message ids ranked by BM25 (best first)."""
    match = fts_query(text)
    if match is None:
        return []
    sql = ('SELECT m.id FROM messages_fts f JOIN messages m ON m.id = f.rowid '
           'WHERE messages_fts MATCH ?')
    args = [match]
    if channel_id is not None:
        sql += ' AND m.channel_id = ?'
        args.append(channel_id)
    sql += ' ORDER BY bm25(messages_fts) LIMIT ?'   # bm25(): lower is better
    args.append(limit)
    return [row[0] for row in db.execute(sql, args).fetchall()]


# ---------------------------------------------------------------- semantic

class VoyageEmbedder:
    """Thin wrapper so the rest of the module never imports voyageai directly."""

    def __init__(self, model=None):
        import voyageai  # optional dependency, only needed with a key
        self.client = voyageai.Client()  # reads VOYAGE_API_KEY
        self.model = model or os.environ.get('VOYAGE_MODEL', 'voyage-3.5')

    def embed(self, texts, input_type):
        result = self.client.embed(texts, model=self.model, input_type=input_type)
        return result.embeddings


_embedder = None
_embedder_checked = False


def get_embedder():
    """The configured embedder, or None when semantic search is off."""
    global _embedder, _embedder_checked
    if not _embedder_checked:
        _embedder_checked = True
        if os.environ.get('VOYAGE_API_KEY'):
            try:
                _embedder = VoyageEmbedder()
            except ImportError:
                _embedder = None
    return _embedder


def set_embedder(embedder):
    """Swap the embedder (tests use a deterministic fake)."""
    global _embedder, _embedder_checked
    _embedder, _embedder_checked = embedder, True


def _normalise(vec):
    norm = sum(x * x for x in vec) ** 0.5 or 1.0
    return [x / norm for x in vec]


def _pack(vec):
    return array('f', _normalise(vec)).tobytes()


def _unpack(blob):
    a = array('f')
    a.frombytes(blob)
    return a


def backfill_embeddings(db, embedder, channel_id=None, cap=MAX_EMBED_BACKFILL):
    """Embed in-scope messages that have no vector yet for this model.

    A message is re-embedded when the model changes, so switching VOYAGE_MODEL
    never mixes vectors from two embedding spaces in one comparison.
    """
    sql = ('SELECT m.id, m.body FROM messages m '
           'LEFT JOIN message_embeddings e ON e.message_id = m.id AND e.model = ? '
           'WHERE e.message_id IS NULL')
    args = [embedder.model]
    if channel_id is not None:
        sql += ' AND m.channel_id = ?'
        args.append(channel_id)
    sql += ' ORDER BY m.id DESC LIMIT ?'   # newest first if we hit the cap
    args.append(cap)
    rows = db.execute(sql, args).fetchall()
    for start in range(0, len(rows), EMBED_BATCH):
        batch = rows[start:start + EMBED_BATCH]
        vectors = embedder.embed([r[1] for r in batch], input_type='document')
        db.executemany(
            'INSERT OR REPLACE INTO message_embeddings (message_id, model, vector) VALUES (?, ?, ?)',
            [(r[0], embedder.model, _pack(v)) for r, v in zip(batch, vectors)])
    db.commit()
    return len(rows)


def semantic_search(db, embedder, text, channel_id=None, limit=CANDIDATES):
    """Message ids ranked by cosine similarity to `text` (best first)."""
    backfill_embeddings(db, embedder, channel_id)
    query = _normalise(embedder.embed([text], input_type='query')[0])
    sql = ('SELECT e.message_id, e.vector FROM message_embeddings e '
           'JOIN messages m ON m.id = e.message_id WHERE e.model = ?')
    args = [embedder.model]
    if channel_id is not None:
        sql += ' AND m.channel_id = ?'
        args.append(channel_id)
    scored = []
    for message_id, blob in db.execute(sql, args):
        vec = _unpack(blob)
        if len(vec) != len(query):
            continue
        scored.append((sum(q * v for q, v in zip(query, vec)), message_id))
    scored.sort(reverse=True)
    return [message_id for _, message_id in scored[:limit]]


# ---------------------------------------------------------------- fusion

def reciprocal_rank_fusion(rankings, k=RRF_K):
    """Merge ranked id lists: score(id) = sum over lists of 1 / (k + rank).

    Ties are broken by the newer message (higher id) so results are stable.
    """
    scores = {}
    for ranking in rankings:
        for rank, message_id in enumerate(ranking, start=1):
            scores[message_id] = scores.get(message_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores, key=lambda mid: (-scores[mid], -mid))


def search(db, text, channel_id=None, k=8):
    """Top-k messages for `text`. Returns (hits, mode) where mode says which
    rankers ran: 'hybrid' or 'keyword'."""
    rankings = [keyword_search(db, text, channel_id)]
    mode = 'keyword'
    embedder = get_embedder()
    if embedder is not None:
        try:
            rankings.append(semantic_search(db, embedder, text, channel_id))
            mode = 'hybrid'
        except Exception as e:  # embedding service down or key revoked: keyword still works
            logger.warning('semantic search skipped: %s', e)
    ids = reciprocal_rank_fusion(rankings)[:k]
    return hydrate(db, ids), mode


def hydrate(db, ids):
    """Message dicts (in the order of `ids`) with the context a reader needs:
    author, channel name, and for replies the message they answer."""
    if not ids:
        return []
    marks = ','.join('?' for _ in ids)
    rows = db.execute(
        'SELECT m.id, m.body, m.channel_id, m.reply_to, u.name AS username, c.name AS channel_name, '
        '       p.body AS parent_body, pu.name AS parent_username '
        'FROM messages m '
        'JOIN users u ON u.id = m.user_id '
        'JOIN channels c ON c.id = m.channel_id '
        'LEFT JOIN messages p ON p.id = m.reply_to '
        'LEFT JOIN users pu ON pu.id = p.user_id '
        'WHERE m.id IN ({})'.format(marks), ids).fetchall()
    by_id = {row['id']: dict(row) for row in rows}
    return [by_id[i] for i in ids if i in by_id]
