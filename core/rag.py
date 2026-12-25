"""RAGService (M6): retrieval over the Mentor knowledge base.

Embeds the question (BAAI/bge-m3 by default; see DEFAULT_EMBED_MODEL) and returns the knowledge
entries with the highest cosine similarity (at most top_k, at least min_score, and within
`margin` of the best score; see SentenceTransformerEmbedder for the calibrated values).
With E5 a small lexical (BM25) score is added, so exact technical words ("PDF",
"README", "git add") count too (see _BM25). Retrieval is best-effort by design
(Sequence 7): if nothing is similar enough, or the embedding model is unavailable, it
returns [] and the Mentor answers from student data alone. It never raises.

Search chunks per entry (see chunk_entry):
  * "body"     : "<English title>. <English text>"            (passage)
  * "body_ar"  : "<first Arabic phrasing>. <content_ar>"      (passage)
  * "phrasing" : each way a student asks the question         (embedded as a query)
                 = the English title + every phrasing in questions_en + title_ar /
                   questions_ar (separated by "|").
E5 compares a question with a question best when both carry "query: ".

Gates (on for E5): E5 scores are compressed, so neither a floor
nor the shape alone separates off-topic questions. Two checks together do better:
  * floor 0.84 on the embedding score (clear off-topic English scores 0.75-0.83);
  * contrast >= 0.035, where contrast = best embedding score - median of all entry
    scores: for a real question one entry stands out, for an off-topic one all entries
    score about the same.
A question that fails either gets no KB entries. Re-calibrate with calibrate_gate.py /
explain() after big KB changes.

Track filter: with a chosen career track only entries for that track or for "all" are
returned (a Backend student never gets Frontend-only entries). Names are compared
case-insensitively and must match the taxonomy's track names. With no track
("Not sure yet"), every entry is eligible.

Content source: every KBEntry carries `source_name` and `source_url`. `load_kb` rejects
an entry without a source (pass `require_source=False` for drafts). The source of every
returned entry is logged; it is never put in the prompt and never shown to the student.

  * `retrieve_with_scores()` returns (entry, score) pairs, for evaluation scripts.
  * `explain()` returns the full picture for one question (all top scores, contrast,
    whether the gate dropped it), for calibration scripts.
  * `build_chunks()` returns the chunks, ready for the pgvector ingestion script
    (M1's `knowledge_base_chunks` table).

Call `warm_up()` once at application start: the first real call otherwise loads the
embedding model inside a student's request.

Vectors are kept in memory (a numpy matrix when numpy is available). The embedder is
injected so tests need no model.
"""
import csv
import json
import logging
import math
import os
import re
import statistics
import threading
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

try:  # numpy ships with sentence-transformers; the pure-Python path is for test setups
    import numpy as _np
except Exception:  # pragma: no cover
    _np = None

log = logging.getLogger(__name__)

DEFAULT_KB_PATH = Path(__file__).resolve().parent.parent / "data" / "KB_Entries.csv"
# One entry = one idea = one vector. KB entries are ~70-90 words, so 150 keeps every
# normal entry whole.
MAX_CHUNK_WORDS = 150
INDEX_RETRY_AFTER_S = 60  # cooldown after a failed index build (see RAGService)
MIN_ENTRIES_FOR_CONTRAST = 5  # the median means little with fewer eligible entries
HUB_NEIGHBOURS = 10  # k nearest other entries used for the hubness score (_hub_scores)

# ---- Embedding model ------------------------------------------------------------------
# bge-m3 finds the right entry more often than multilingual-e5-base and separates
# off-topic questions better. Costs: ~2.3 GB download, a slow index build at start-up
# (call warm_up() once when the app starts).
DEFAULT_EMBED_MODEL = "BAAI/bge-m3"
EMBED_MODEL_ENV = "MA3AYA_EMBED_MODEL"
# Local copy of the default model, made once by download_model.py. When it exists it is
# used instead of the Hugging Face Hub, fully offline: no network check at start-up, so a
# slow or broken connection (or a Hub outage) cannot break the index.
LOCAL_MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "bge-m3"
# Memory limits for encoding (see SentenceTransformerEmbedder._encode).
MAX_SEQ_LENGTH = 512
ENCODE_BATCH_SIZE = 8
BGE_M3_SETTINGS = {
    # bge-m3 cosine scores are on another scale than E5, so E5's gates do not transfer.
    # Floor 0.55 keeps the correct entries of clear questions and blocks clear off-topic
    # ones. The contrast gate blocked nothing more with this floor, so it stays off.
    "default_min_score": 0.55,
    "default_min_contrast": None,
    # bge-m3 scores spread wider: top_k=3 is the limit, no margin needed.
    "default_margin": None,
    "default_lexical_weight": 0.015,
    # Hub correction did not help bge-m3, so it stays off.
    "default_hub_weight": 0.0,
}

_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")


@dataclass(frozen=True)
class KBEntry:
    id: str
    title: str
    text: str
    category: str = ""
    track: str = "all"
    source_name: str = ""
    source_url: str = ""
    # Arabic ways a student asks it, separated by "|" (search only). load_kb also appends
    # a questions_ar column here when the CSV has one.
    title_ar: str = ""
    # Arabic translation of `text` (column content_ar). Used for search and given to the
    # LLM next to the English for Arabic replies. Shown to students as-is (safe fallback
    # card) only once a person has reviewed it: text_ar_status == "reviewed".
    text_ar: str = ""
    text_ar_status: str = ""
    # Extra English ways a student asks it, separated by "|" (column questions_en,
    # optional; search only). The English title is always used as a phrasing too.
    questions_en: str = ""


@dataclass(frozen=True)
class KBChunk:
    entry_id: str
    chunk_index: int
    text: str  # body chunks start with the entry title
    # "body" = title + entry text (a passage); "body_ar" = the same in Arabic (a passage,
    # from content_ar); "phrasing" = a way a student asks it, Arabic or English
    # (a question). E5 compares a question to a question best with "query: " on both
    # sides, so phrasing chunks are embedded as queries (also in the pgvector ingestion).
    kind: str = "body"


def _first(row, *keys):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def _split_phrasings(text):
    return [p.strip() for p in str(text or "").split("|") if p.strip()]


def load_kb(path=DEFAULT_KB_PATH, require_source=True):
    """Read the KB from a CSV (id, title, content) or a JSON file (id, title, text).

    Source columns: source_name (or source) and source_url (or url / link). With
    require_source=True (the default) an entry missing either one raises ValueError, so
    an unsourced entry never reaches students.

    Optional search columns: questions_en and questions_ar ("|"-separated phrasings).
    """
    if str(path).lower().endswith(".csv"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = [{**r, "text": r.get("content") or r.get("text") or ""}
                    for r in csv.DictReader(f)]
    else:
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
    entries, seen = [], set()
    for row in rows:
        for key in ("id", "title", "text"):
            if not str(row.get(key, "")).strip():
                raise ValueError(f"knowledge entry is missing '{key}': {row}")
        if row["id"] in seen:
            raise ValueError(f"duplicate knowledge entry id: {row['id']}")
        seen.add(row["id"])
        source_name = _first(row, "source_name", "source")
        source_url = _first(row, "source_url", "url", "link")
        if require_source and not (source_name and source_url):
            raise ValueError(
                f"knowledge entry '{row['id']}' has no source "
                "(source_name and source_url are required; use require_source=False for drafts)"
            )
        title_ar = " | ".join(
            p for p in (str(row.get("title_ar") or "").strip(),
                        str(row.get("questions_ar") or "").strip()) if p
        )
        entries.append(
            KBEntry(
                id=row["id"],
                title=row["title"],
                text=row["text"],
                category=row.get("category") or row.get("topic") or "",
                track=row.get("track") or "all",
                source_name=source_name,
                source_url=source_url,
                title_ar=title_ar,
                text_ar=str(row.get("content_ar") or row.get("text_ar") or "").strip(),
                text_ar_status=str(row.get("content_ar_status") or row.get("text_ar_status") or "")
                .strip().lower(),
                questions_en=str(row.get("questions_en") or "").strip(),
            )
        )
    return entries


def chunk_entry(entry, max_words=MAX_CHUNK_WORDS):
    """Split one entry into search chunks.

    Body chunks are "<title>. <body part>" (split at sentence ends only when the text is
    longer than `max_words`). The Arabic translation gets the same treatment ("body_ar").
    Then every way a student asks the question becomes its own "phrasing" chunk: the
    English title, each questions_en phrasing, and each Arabic phrasing (title_ar,
    "|"-separated). Duplicate phrasings are kept once.
    """
    chunks = _body_chunks(entry, max_words)
    # The Arabic translation is searched as passages too, so an Arabic question is
    # compared with Arabic text instead of only crossing languages.
    ar_phrasings = _split_phrasings(entry.title_ar)
    if entry.text_ar:
        ar_title = ar_phrasings[0] if ar_phrasings else entry.title
        for c in _body_chunks(KBEntry(entry.id, ar_title, entry.text_ar), max_words):
            chunks.append(KBChunk(entry.id, len(chunks), c.text, kind="body_ar"))
    # Students say the same thing in different words; each phrasing is its own chunk.
    # The English title is a question too: without it, English questions could only
    # match passages (weaker with E5) while Arabic ones matched questions.
    seen = set()
    for phrasing in [entry.title.strip(), *_split_phrasings(entry.questions_en), *ar_phrasings]:
        key = phrasing.casefold()
        if phrasing and key not in seen:
            seen.add(key)
            chunks.append(KBChunk(entry.id, len(chunks), phrasing, kind="phrasing"))
    return chunks


# ---- Lexical (BM25) scores -------------------------------------------------------
# Embeddings miss exact technical words ("PDF", "README", "LinkedIn", "git add"); a small
# BM25 score over title + text + phrasings adds them back. Arabic is normalized (hamza
# forms, taa marbuta, alef maqsura, "ال" and common prefixes) so spelling variants match.
_AR_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": ""})
_STOP = frozenset(
    "a an the i my me to of in on for and or do how what why is are can should when which "
    "with it be does as at from that this your you about so not just".split()
    + "في من على عن الى ان و ب ل ال اللي ده دي هل ايه ازاي اعمل عشان علشان لو ولا او مع "
      "بتاع بتاعي انا".split()
)


def _lex_tokens(text):
    text = re.sub(r"[ً-ْ]", "", str(text).lower()).translate(_AR_NORM)
    out = []
    for w in re.findall(r"[a-z0-9+#.]+|[؀-ۿ]+", text):
        w = w.strip(".")
        if re.match(r"[؀-ۿ]", w):
            w = re.sub(r"^(وال|بال|فال|كال|لل|ال)(?=\w{2,})", "", w)
        if len(w) > 1 and w not in _STOP:
            out.append(w)
    return out


class _BM25:
    def __init__(self, entries, k1=1.2, b=0.75):
        self.k1, self.b = k1, b
        self.tf = {e.id: Counter(_lex_tokens(
            f"{e.title} {e.text} {e.questions_en.replace('|', ' ')} "
            f"{e.title_ar.replace('|', ' ')} {e.text_ar}")) for e in entries}
        self.len = {i: sum(c.values()) for i, c in self.tf.items()}
        self.avg = (sum(self.len.values()) / len(self.len)) if self.len else 1.0
        self.df = Counter(w for c in self.tf.values() for w in c)
        self.n = len(self.tf)

    def scores(self, question):
        """{entry_id: score / best score}, in [0, 1]; all 0 when no word matches."""
        words = _lex_tokens(question)
        raw = {}
        for i, counts in self.tf.items():
            s = 0.0
            for w in words:
                f = counts.get(w)
                if f:
                    idf = math.log(1 + (self.n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                    s += idf * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            raw[i] = s
        top = max(raw.values(), default=0.0)
        return {i: s / top for i, s in raw.items()} if top > 0 else {i: 0.0 for i in raw}


def _body_chunks(entry, max_words):
    words_total = entry.text.split()
    if len(words_total) <= max_words:
        return [KBChunk(entry.id, 0, f"{entry.title}. {entry.text.strip()}")]

    pieces = []
    for sentence in _SENTENCE_END.split(entry.text.strip()):
        words = sentence.split()
        while len(words) > max_words:  # over-long sentence: hard cut
            pieces.append(words[:max_words])
            words = words[max_words:]
        if words:
            pieces.append(words)

    bodies, current = [], []
    for words in pieces:
        if current and len(current) + len(words) > max_words:
            bodies.append(current)
            current = []
        current = current + words
    if current:
        bodies.append(current)

    return [
        KBChunk(entry.id, i, f"{entry.title}. {' '.join(body)}")
        for i, body in enumerate(bodies)
    ]


class SentenceTransformerEmbedder:
    """Multilingual (Arabic + English) sentence embedder. Loaded lazily, so importing this
    module never needs sentence-transformers or a download."""

    def __init__(self, model_name=None):
        # Default model: BAAI/bge-m3 (see BGE_M3_SETTINGS). Set the
        # environment variable MA3AYA_EMBED_MODEL=intfloat/multilingual-e5-base to go back
        # to E5 with its own calibrated settings, without touching the code.
        # Order: explicit argument, then the environment variable, then the local copy in
        # models/bge-m3 (see download_model.py), then the Hub name.
        model_name = model_name or os.environ.get(EMBED_MODEL_ENV)
        if not model_name:
            model_name = (str(LOCAL_MODEL_DIR) if (LOCAL_MODEL_DIR / "config.json").is_file()
                          else DEFAULT_EMBED_MODEL)
        self.model_name = model_name
        self._model = None
        # A local folder is loaded with the Hub switched off (see _encode).
        self._local = Path(model_name).is_dir()
        short = re.split(r"[\\/]", model_name.rstrip("\\/"))[-1].lower()
        if short == "bge-m3":
            self._query_prefix = self._passage_prefix = ""  # bge-m3 needs no prefixes
            for key, value in BGE_M3_SETTINGS.items():
                setattr(self, key, value)
            return
        # E5 needs "query: " / "passage: " prefixes, and its cosine scores are much higher
        is_e5 = "e5" in short.split("-")
        self._query_prefix = "query: " if is_e5 else ""
        self._passage_prefix = "passage: " if is_e5 else ""
        # E5 settings (kept for rollback). Both gates sit a safety gap below the lowest
        # values seen for real questions. Arabic off-topic questions score as high as real
        # ones with E5; SCOPE 1 in the prompt handles them. Re-run calibrate_gate.py and
        # retrieval_ablation.py after any big KB change.
        self.default_min_score = 0.84 if is_e5 else 0.25
        # The margin keeps only entries close to the best one.
        self.default_margin = 0.06 if is_e5 else None
        # Weight of the lexical (BM25) score added to the embedding score, see _BM25.
        # A higher weight pushes correct entries out of the top 3 on shared words.
        self.default_lexical_weight = 0.015 if is_e5 else 0.0
        # Contrast gate (best - median score): see the module docstring.
        self.default_min_contrast = 0.035 if is_e5 else None
        # Hub correction, see RAGService._hub_scores().
        self.default_hub_weight = 1.0 if is_e5 else 0.0

    def embed(self, texts):
        """Vectors for knowledge base passages (body chunks; also used by ingestion)."""
        return self._encode([self._passage_prefix + t for t in texts])

    def embed_queries(self, texts):
        """Vectors for question-like chunks (phrasings): same prefix as a question."""
        return self._encode([self._query_prefix + t for t in texts])

    def embed_query(self, question):
        """Vector for a student's question."""
        return self._encode([self._query_prefix + question])[0]

    def _encode(self, texts):
        if self._model is None:
            if self._local:
                # Must be set before transformers is imported: no Hub calls at all.
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
                os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            # bge-m3 accepts up to 8192 tokens, and memory grows with text length. KB
            # chunks and questions are far shorter than 512 tokens, so this cap does not
            # change any score; it only stops a long text from exhausting the RAM.
            if (getattr(self._model, "max_seq_length", None) or 0) > MAX_SEQ_LENGTH:
                self._model.max_seq_length = MAX_SEQ_LENGTH
        # Small batches keep peak memory low on laptops (same vectors, a little slower).
        vectors = self._model.encode(texts, batch_size=ENCODE_BATCH_SIZE)
        return [[float(x) for x in v] for v in vectors]


def _normalize(vec):
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else list(vec)


class RAGService:
    def __init__(self, entries, embedder=None, min_score=None, top_k=3,
                 max_chunk_words=MAX_CHUNK_WORDS, margin="default", lexical_weight="default",
                 min_contrast="default", hub_weight="default"):
        self.entries = list(entries)
        self.embedder = embedder if embedder is not None else SentenceTransformerEmbedder()
        if min_score is None:  # the right threshold depends on the model
            min_score = getattr(self.embedder, "default_min_score", 0.25)
        self.min_score = min_score
        # Keep only entries within `margin` of the best score (None = no margin filter).
        # "default" takes the embedder's calibrated value (fake test embedders have none).
        if margin == "default":
            margin = getattr(self.embedder, "default_margin", None)
        self.margin = margin
        # Final score = embedding score + lexical_weight * BM25 (0..1). The floor
        # (min_score) applies to the embedding score alone; the margin to the final score.
        if lexical_weight == "default":
            lexical_weight = getattr(self.embedder, "default_lexical_weight", 0.0)
        self.lexical_weight = lexical_weight or 0.0
        # Contrast gate (None = off), see the module docstring and explain().
        if min_contrast == "default":
            min_contrast = getattr(self.embedder, "default_min_contrast", None)
        self.min_contrast = min_contrast
        # Hub correction weight (0 = off), see _hub_scores(). Affects ranking only.
        if hub_weight == "default":
            hub_weight = getattr(self.embedder, "default_hub_weight", 0.0)
        self.hub_weight = hub_weight or 0.0
        self._hub = {}
        self._bm25 = _BM25(self.entries) if self.lexical_weight else None
        # 3, not 5: every extra entry is one more near-miss the LLM may copy from or cite.
        self.top_k = top_k
        self.max_chunk_words = max_chunk_words
        self._by_id = {e.id: e for e in self.entries}
        self._chunks = None
        self._vectors = None
        self._matrix = None  # numpy copy of _vectors (fast scoring), when numpy exists
        self._lock = threading.Lock()
        # After a failed indexing (model missing / offline), wait before trying again:
        # otherwise EVERY student request repeats the slow model load and eats its budget.
        self.retry_after_s = INDEX_RETRY_AFTER_S
        self._failed_at = None

    def build_chunks(self):
        """All chunks of the KB, in entry order (input for the pgvector ingestion)."""
        return [c for e in self.entries for c in chunk_entry(e, self.max_chunk_words)]

    def _ensure_index(self, force=False):
        with self._lock:
            if self._vectors is not None:
                return True
            if (
                not force
                and self._failed_at is not None
                and time.monotonic() - self._failed_at < self.retry_after_s
            ):
                return False  # failed recently: answer without retrieval for now
            try:
                chunks = self.build_chunks()
                vectors = self._embed_chunks(chunks)
                if len(vectors) != len(chunks):
                    raise ValueError(f"embedder returned {len(vectors)} vectors for {len(chunks)} chunks")
                self._chunks, self._vectors = chunks, vectors
                self._matrix = _np.asarray(vectors, dtype=_np.float64) if _np is not None else None
                self._hub = self._hub_scores(chunks)
                self._failed_at = None
                return True
            except Exception as e:  # model missing / offline: retry after the cooldown
                log.warning("knowledge base indexing failed: %r", e)
                self._failed_at = time.monotonic()
                return False

    def _hub_scores(self, chunks, k=HUB_NEIGHBOURS):
        """{entry_id: centered hubness} computed from the KB alone (no eval questions).

        Some entries are "hubs": broad entries (track choice, motivation, study habits) that
        sit close to MANY questions and win questions that belong to a more specific entry.
        Hubness of an entry = mean similarity between its chunks and the phrasings (student
        questions) of its k nearest OTHER entries. It is centered on the KB mean, so with
        hub_weight w the final score moves by -w * (hub - mean): hubs go down a little,
        specific entries up a little. This is the CSLS correction used for nearest-neighbour
        search in embedding spaces. The gates (floor, contrast) never see it.
        Returns {} without numpy or with fewer than 3 entries (no correction)."""
        try:
            if self._matrix is None or len(self.entries) < 3:
                return {}
            ids = [c.entry_id for c in chunks]
            entry_ids = list(dict.fromkeys(ids))
            phr = [i for i, c in enumerate(chunks) if c.kind == "phrasing"]
            if not phr:
                return {}
            sims = self._matrix @ self._matrix[phr].T          # chunks x phrasings
            rows = {e: [i for i, x in enumerate(ids) if x == e] for e in entry_ids}
            owners = [ids[i] for i in phr]
            cols = {e: [j for j, o in enumerate(owners) if o == e] for e in entry_ids}
            n = len(entry_ids)
            pair = _np.full((n, n), -_np.inf)
            per_entry = _np.vstack([sims[rows[e]].max(axis=0) for e in entry_ids])  # n x phr
            for b, f in enumerate(entry_ids):
                if cols[f]:
                    pair[:, b] = per_entry[:, cols[f]].max(axis=1)
            _np.fill_diagonal(pair, -_np.inf)
            kk = max(1, min(k, n - 1))
            top = _np.sort(pair, axis=1)[:, -kk:]
            top = _np.where(_np.isfinite(top), top, _np.nan)
            hub = _np.nanmean(top, axis=1)
            hub = _np.nan_to_num(hub - _np.nanmean(hub))
            return {e: float(h) for e, h in zip(entry_ids, hub)}
        except Exception as e:  # never break retrieval for an optional correction
            log.warning("hubness scores failed: %r", e)
            return {}

    def _embed_chunks(self, chunks):
        """Passages with embed(); phrasings with embed_queries() when the embedder has it
        (fake test embedders may only have embed()). Order follows `chunks`."""
        embed_queries = getattr(self.embedder, "embed_queries", None)
        if embed_queries is None:
            return [_normalize(v) for v in self.embedder.embed([c.text for c in chunks])]
        body = [i for i, c in enumerate(chunks) if c.kind != "phrasing"]
        phr = [i for i, c in enumerate(chunks) if c.kind == "phrasing"]
        out = [None] * len(chunks)
        for idx, vecs in ((body, self.embedder.embed([chunks[i].text for i in body]) if body else []),
                          (phr, embed_queries([chunks[i].text for i in phr]) if phr else [])):
            vecs = list(vecs)
            if len(vecs) != len(idx):
                return vecs  # wrong count: the caller reports it
            for i, v in zip(idx, vecs):
                out[i] = _normalize(v)
        return out

    def warm_up(self):
        """Build the index now (loads the embedding model). True if it is ready.
        Always tries, even right after a failure."""
        return self._ensure_index(force=True)

    @staticmethod
    def _track_ok(entry, track):
        if not track:
            return True
        entry_track = (entry.track or "all").strip().casefold()
        return entry_track in ("all", "") or entry_track == str(track).strip().casefold()

    def _chunk_similarities(self, q):
        """Cosine similarity of the (normalized) question with every chunk, in chunk order."""
        if self._matrix is not None:
            return (self._matrix @ _np.asarray(q, dtype=_np.float64)).tolist()
        return [sum(a * b for a, b in zip(q, vec)) for vec in self._vectors]

    def explain(self, question, track=None, show=10):
        """Everything retrieval decided for one question, for evaluation/calibration:

        {"results": [(entry, final_score)],   # what retrieve_with_scores returns
         "top": [(entry_id, embedding_score)],  # best `show` eligible entries, any score
         "contrast": float | None,           # best - median embedding score
         "gated": bool}                      # True if the contrast gate dropped it

        Never raises: on any failure it returns empty results.
        """
        empty = {"results": [], "top": [], "contrast": None, "gated": False}
        if not self.entries or not str(question).strip():
            return empty
        if not self._ensure_index():
            return empty
        try:
            # fake embedders in tests may only have embed()
            embed_query = getattr(self.embedder, "embed_query", None)
            vector = embed_query(question) if embed_query else self.embedder.embed([question])[0]
            q = _normalize(vector)
            sims = self._chunk_similarities(q)
        except Exception as e:
            log.warning("question embedding failed: %r", e)
            return empty

        # An entry's embedding score is the best score of its chunks.
        best = {}
        for chunk, score in zip(self._chunks, sims):
            entry = self._by_id[chunk.entry_id]
            if not self._track_ok(entry, track):
                continue
            if score > best.get(entry.id, float("-inf")):
                best[entry.id] = score
        if not best:
            return empty

        ranked = sorted(best.items(), key=lambda kv: -kv[1])
        values = [s for _, s in ranked]
        contrast = (values[0] - statistics.median(values)
                    if len(values) >= MIN_ENTRIES_FOR_CONTRAST else None)
        info = {"results": [], "top": ranked[:show], "contrast": contrast, "gated": False}

        if self.min_contrast is not None and contrast is not None and contrast < self.min_contrast:
            info["gated"] = True
            log.info("no KB entry: contrast %.3f < %.3f", contrast, self.min_contrast)
            return info

        lexical = self._bm25.scores(question) if self._bm25 else {}
        hub = self._hub if self.hub_weight else {}
        scored = [(self._by_id[i],
                   s + self.lexical_weight * lexical.get(i, 0.0) - self.hub_weight * hub.get(i, 0.0))
                  for i, s in best.items() if s >= self.min_score]
        scored.sort(key=lambda pair: -pair[1])
        if self.margin is not None and scored:
            top = scored[0][1]
            limit = self.margin + self.lexical_weight  # final scores spread a bit wider
            scored = [(e, s) for e, s in scored if top - s <= limit]
        info["results"] = scored[: self.top_k]
        for entry, score in info["results"]:  # internal traceability, never shown to students
            log.info(
                "retrieved KB entry %s (score=%.3f, source=%s %s)",
                entry.id, score, entry.source_name or "?", entry.source_url or "",
            )
        return info

    def retrieve_with_scores(self, question, track=None):
        """[(entry, score)], best first, at most top_k, only scores >= min_score.
        An entry's score is the best score of its chunks. Never raises."""
        return self.explain(question, track)["results"]

    def retrieve(self, question, track=None):
        return [entry for entry, _ in self.retrieve_with_scores(question, track)]
