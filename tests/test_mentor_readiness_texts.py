"""The fairness statement and next step the server adds to a Mentor reply follow the reply
language and come from docs/readiness/messages_catalog.json (book chapter, section 6).

Only "Employability Score: X/100" stays in English in both languages.
"""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "readiness_engine"))

from engine_helpers import FIXED_NOW, load_fixtures, make_input  # noqa: E402

from app.readiness_engine import EmployabilityEngine  # noqa: E402
from app.readiness_engine.bias import BIAS_STATEMENT_TEXT, BIAS_STATEMENT_VERSION  # noqa: E402
from app.readiness_engine.response import success_body  # noqa: E402
from core import readiness_texts  # noqa: E402
from core.safe_fallback import build_safe_reply  # noqa: E402
from core.schemas import StudentData  # noqa: E402
from test_api import database_url, onboard, request, sign_in  # noqa: E402,F401
from test_cv_api import make_docx, upload  # noqa: E402
from test_mentor import FakeLLM, mentor_client  # noqa: E402

CATALOG = json.loads((ROOT / "docs" / "readiness" / "messages_catalog.json").read_text(encoding="utf-8"))
ENGINE = EmployabilityEngine(clock=lambda: FIXED_NOW)
LATIN = re.compile(r"[A-Za-z]")


def _bodies():
    """Real readiness response data for every fixture case, plus one 'maintain' case."""
    fixtures = load_fixtures()
    bodies = [success_body(ENGINE.compute(make_input(case)))["data"] for case in fixtures["cases"]]
    base = next(c for c in fixtures["cases"] if c["id"] == "B_backend_medium")
    track = make_input(base).track
    full = {r.skill_code: r.target_level for r in track.requirements}
    bodies.append(success_body(ENGINE.compute(make_input({**base, "skills": full})))["data"])
    return bodies


BODIES = _bodies()


def _without_skill_names(text, data):
    """Arabic text with the names the catalog keeps in English (skill/track) removed."""
    names = [data["track_name"], data["next_action"].get("skill_name") or ""]
    for name in sorted(filter(None, names), key=len, reverse=True):
        text = text.replace(name, "")
    return text


def test_every_next_action_kind_is_covered():
    keys = {readiness_texts.next_action_key(d["next_action"]) for d in BODIES}
    assert keys == {"maintain", "improve_skill_new", "improve_skill_level_up"}


@pytest.mark.parametrize("data", BODIES, ids=[str(i) for i in range(len(BODIES))])
def test_english_is_exactly_what_the_readiness_engine_sends(data):
    assert readiness_texts.next_step(data, "en") == data["next_action"]["message"]
    assert readiness_texts.fairness_statement(data, "en") == data["bias_fairness_statement"]["text"]


@pytest.mark.parametrize("data", BODIES, ids=[str(i) for i in range(len(BODIES))])
def test_arabic_comes_from_the_catalog_and_has_no_english_sentence(data):
    step = readiness_texts.next_step(data, "ar")
    key = readiness_texts.next_action_key(data["next_action"])
    assert step is not None and step != data["next_action"]["message"]
    assert step.startswith(CATALOG["next_action"][key]["ar"].split("{")[0])
    assert not LATIN.search(_without_skill_names(step, data))
    assert "{" not in step
    fairness = readiness_texts.fairness_statement(data, "ar")
    assert fairness == CATALOG["bias_statement"][BIAS_STATEMENT_VERSION]["ar"]


def test_type_label_follows_the_top_gap_requirement_type():
    data = next(d for d in BODIES if readiness_texts.next_action_key(d["next_action"]) == "improve_skill_new")
    label = CATALOG["type_label"][data["skill_gaps"][0]["requirement_type"]]
    assert label["ar"] in readiness_texts.next_step(data, "ar")
    assert label["en"] in readiness_texts.next_step(data, "en")


def test_unknown_version_or_type_gives_no_text_instead_of_english():
    data = json.loads(json.dumps(BODIES[0]))
    data["bias_fairness_statement"]["version"] = "bfs-9.9"
    data["next_action"]["type"] = "something_new"
    assert readiness_texts.fairness_statement(data, "ar") is None
    assert readiness_texts.next_step(data, "ar") is None


def test_catalog_bias_text_is_still_the_engine_text():
    assert CATALOG["bias_statement"][BIAS_STATEMENT_VERSION]["en"] == BIAS_STATEMENT_TEXT


def test_score_is_never_shown_without_its_fairness_statement():
    student = StudentData(readiness_score=60, cv_analyzed=True)
    assert student.shown_score is None
    reply = build_safe_reply(student, language="ar")
    assert reply.readiness_score is None and reply.fairness_statement is None


def test_safe_fallback_uses_the_given_reply_language_texts():
    data = next(d for d in BODIES if d["next_action"]["type"] == "improve_skill")
    student = StudentData(
        readiness_score=data["employability_score"]["value"], cv_analyzed=True,
        fairness_statement=readiness_texts.fairness_statement(data, "ar"),
        next_step=readiness_texts.next_step(data, "ar"),
    )
    reply = build_safe_reply(student, language="ar")
    assert reply.fairness_statement == CATALOG["bias_statement"][BIAS_STATEMENT_VERSION]["ar"]
    assert reply.next_step == readiness_texts.next_step(data, "ar")
    score_card = next(c for c in reply.cards if c.text.startswith("Employability Score:"))
    assert score_card.text == f"Employability Score: {data['employability_score']['value']}/100"


# ---- through the API: assessment -> CV -> mentor --------------------------------------

def _student_with_score(client):
    headers, _ = sign_in(client)
    onboard(client, headers)
    attempt = request(client, "POST", "/assessments", 201, headers=headers)
    answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
    request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)
    upload(client, headers, make_docx())
    return headers, request(client, "GET", "/readiness", 200, headers=headers)["data"]


@pytest.mark.parametrize("message, lang", [
    ("How do I improve my CV?", "en"),
    ("إزاي أحسّن الـ CV بتاعي؟", "ar"),
    ("ezay a7asen el cv bta3y?", "ar"),  # Franco-Arabic counts as Arabic
])
def test_mentor_reply_carries_readiness_texts_in_the_reply_language(database_url, message, lang):
    with mentor_client(database_url) as client:
        headers, data = _student_with_score(client)
        reply = request(client, "POST", "/mentor/chat", headers=headers, json={"message": message})
        assert reply["language"] == lang
        assert reply["readiness_score"] == data["employability_score"]["value"]
        assert reply["fairness_statement"] == CATALOG["bias_statement"][data["bias_fairness_statement"]["version"]][lang]
        assert reply["next_step"] == readiness_texts.next_step(data, lang)
        if lang == "ar":
            assert reply["fairness_statement"] != data["bias_fairness_statement"]["text"]
            assert reply["next_step"] != data["next_action"]["message"]


def test_fallback_reply_also_uses_the_reply_language(database_url):
    with mentor_client(database_url, llm=FakeLLM(fail=True)) as client:
        headers, data = _student_with_score(client)
        reply = request(client, "POST", "/mentor/chat", headers=headers, json={"message": "إزاي أحسّن الـ CV؟"})
        assert reply["source"] == "fallback" and reply["language"] == "ar"
        assert reply["fairness_statement"] == CATALOG["bias_statement"][data["bias_fairness_statement"]["version"]]["ar"]
        assert reply["next_step"] == readiness_texts.next_step(data, "ar")
        assert reply["next_actions"] == [reply["next_step"]]
        assert f"Employability Score: {data['employability_score']['value']}/100" in [c["text"] for c in reply["cards"]]


def test_off_topic_reply_drops_score_fairness_and_next_step(database_url):
    class OffTopic(FakeLLM):
        def generate(self, prompt, system=None, use_cache=True, budget_s=15):
            reply = super().generate(prompt, system, use_cache, budget_s)
            return {**reply, "intent": "out_of_scope", "context_used": []}

    with mentor_client(database_url, llm=OffTopic()) as client:
        headers, _ = _student_with_score(client)
        reply = request(client, "POST", "/mentor/chat", headers=headers, json={"message": "What's the weather today?"})
        assert reply["intent"] == "out_of_scope"
        assert reply["readiness_score"] is None and reply["fairness_statement"] is None and reply["next_step"] is None


def test_no_score_before_a_cv_is_analyzed(database_url):
    with mentor_client(database_url) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        reply = request(client, "POST", "/mentor/chat", headers=headers, json={"message": "إزاي أبدأ؟"})
        assert reply["readiness_score"] is None and reply["fairness_statement"] is None


# ---- the mentor's own fixed Arabic copy follows the catalog's rules --------------------

from app.mentor import NEXT_STEP  # noqa: E402
from core.messages import MESSAGES  # noqa: E402

# The catalog test's list (tests/readiness_engine/test_engine_messages_catalog.py) plus the
# second-person verb the mentor copy used to have.
GENDERED = {"أكمل", "ارفع", "اختر", "ابدأ", "حاول", "واصل", "استخدم", "طور", "قو", "تمتلكها", "تعمل", "أنت",
            "لتعرف", "تحتاج"}
DIACRITICS = re.compile("[\u064B-\u0652]")


def _arabic_copy():
    texts = list(NEXT_STEP["ar"].split("{")[:1])
    for value in MESSAGES["ar"].values():
        texts += value if isinstance(value, list) else [value]
    return texts


@pytest.mark.parametrize("text", _arabic_copy())
def test_mentor_arabic_copy_is_neutral_and_makes_no_probability_claim(text):
    assert not re.search(r"%|نسبة|فرصة|احتمال", text), text
    words = {DIACRITICS.sub("", w) for w in re.findall(r"[\u0600-\u06FF]+", text)}
    assert not words & GENDERED, (text, words & GENDERED)


def test_roadmap_step_is_a_noun_not_an_imperative():
    assert NEXT_STEP["ar"].startswith("تعلُّم")  # damma: the noun "learning", never the imperative


def test_mentor_reads_the_cv_analyzer_taxonomy():
    """One copy of the current aliases (v3, = migration 0006_skill_aliases), not a separate one."""
    from core import skill_vocabulary
    from cv_analyzer import taxonomy

    assert skill_vocabulary.DEFAULT_TAXONOMY_DIR.resolve() == taxonomy.DEFAULT_TAXONOMY_DIR.resolve()
    assert not (ROOT / "data" / "taxonomy").exists()
