import json

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, func, select

from app.mentor_kb import DatabaseRetriever, sync_knowledge_base
from app.models import Base, Conversation, KnowledgeBaseChunk, KnowledgeBaseEntry, Message
from core.rag import KBEntry, RAGService
from llm.llm_client import LLMUnavailableError
from test_api import database_url, onboard, request, sign_in, start_client  # noqa: F401

WORDS = ["cv", "projects", "interview", "git", "branches", "sql"]
ENTRIES = [
    KBEntry("cv-1", "How do I write a CV?", "Put projects first in the CV.", source_name="s", source_url="u",
            title_ar="ازاي اكتب cv | cv للمبتدئين", text_ar="ابدأ بالمشاريع", text_ar_status="draft"),
    KBEntry("git-1", "What are git branches?", "Branches isolate work in git.", source_name="s", source_url="u"),
    KBEntry("int-1", "How do I prepare for an interview?", "Practise interview questions.",
            source_name="s", source_url="u"),
]


class FakeEmbedder:
    model_name = "fake/word-counter"

    def __init__(self):
        self.embedded = 0

    def embed(self, texts):
        self.embedded += len(texts)
        return [[float(text.lower().count(word)) for word in WORDS] + [0.01] for text in texts]


class FakeLLM:
    def __init__(self, context=(), fail=False):
        self.context, self.fail, self.prompts = list(context), fail, []

    def generate(self, prompt, system=None, use_cache=True, budget_s=15):
        self.prompts.append(prompt)
        if self.fail:
            raise LLMUnavailableError("no key")
        return {"intent": "advice", "context_used": self.context,
                "recommendation": "Put your best work at the top of the page.",
                "reason": "Readers look there first.", "next_actions": ["Write a first draft today"],
                "requires_confirmation": False}


def mentor_client(database_url, llm=None):
    client = start_client(database_url, 4)
    engine = client.app.state.mentor_engine
    engine.llm = llm or FakeLLM()
    engine.retriever = DatabaseRetriever(client.app.state.session_factory, FakeEmbedder())
    return client


def ask(client, headers, message="How do I write a CV?", status=200, **extra):
    return request(client, "POST", "/mentor/chat", status, headers=headers, json={"message": message, **extra})


def student_data(prompt):
    return json.loads(prompt.split("<student_data>\n")[1].split("\n</student_data>")[0])


def test_migration_matches_the_models(database_url):
    with start_client(database_url, 4):
        engine = create_engine(database_url)
        with engine.connect() as connection:
            changes = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        engine.dispose()
    tables = {"conversations", "messages", "knowledge_base_entries", "knowledge_base_chunks"}
    assert not [change for change in changes if any(table in str(change) for table in tables)]


def test_mentor_is_hidden_before_release_4(database_url):
    with start_client(database_url, 3) as client:
        assert "/api/v1/mentor/chat" not in client.get("/openapi.json").json()["paths"]
    with start_client(database_url, 4) as client:
        assert "/api/v1/mentor/chat" in client.get("/openapi.json").json()["paths"]


def test_chat_answers_from_the_stored_kb_and_saves_the_conversation(database_url):
    llm = FakeLLM(context=["cv-1"])
    with mentor_client(database_url, llm) as client:
        factory = client.app.state.session_factory
        sync_knowledge_base(factory, ENTRIES, FakeEmbedder())
        headers, _ = sign_in(client)
        onboard(client, headers)
        first = ask(client, headers)
        assert first["source"] == "llm" and first["grounded"] and first["context_used"] == ["cv-1"]
        assert first["readiness_score"] is None and first["requires_confirmation"] is False
        assert "Put projects first in the CV." in llm.prompts[0]
        second = ask(client, headers, conversation_id=first["conversation_id"])
        assert second["conversation_id"] == first["conversation_id"]
        assert second["message_id"] > first["message_id"]
        with factory() as db:
            rows = list(db.scalars(select(Message).order_by(Message.id)))
            assert [row.sender for row in rows] == ["student", "mentor", "student", "mentor"]
            assert rows[0].content == "How do I write a CV?" and rows[0].reply is None
            assert rows[1].id == first["message_id"] and rows[1].reply["context_used"] == ["cv-1"]


def test_chat_works_without_the_llm_or_the_kb(database_url):
    with mentor_client(database_url, FakeLLM(fail=True)) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        reply = ask(client, headers, "ازاي اكتب السيرة الذاتية؟")
        assert reply["source"] == "fallback" and reply["language"] == "ar" and reply["recommendation"]
        with client.app.state.session_factory() as db:
            assert db.scalar(select(func.count()).select_from(Message)) == 2


def test_chat_checks_the_request(database_url):
    with mentor_client(database_url) as client:
        request(client, "POST", "/mentor/chat", 401, json={"message": "Hi"})
        headers, _ = sign_in(client)
        assert ask(client, headers, status=409)["error"]["code"] == "onboarding_required"
        onboard(client, headers)
        assert ask(client, headers, "   ", 422)["error"]["code"] == "invalid_message"
        ask(client, headers, "x" * 2001, 422)
        mine = ask(client, headers)["conversation_id"]
        other, _ = sign_in(client, "other@example.com")
        onboard(client, other)
        error = ask(client, other, status=404, conversation_id=mine)["error"]
        assert error["code"] == "conversation_not_found"
        with client.app.state.session_factory() as db:
            assert db.scalar(select(func.count()).select_from(Conversation)) == 1


def test_student_can_reopen_old_conversations(database_url):
    with mentor_client(database_url) as client:
        request(client, "GET", "/mentor/conversations", 401)
        headers, _ = sign_in(client)
        onboard(client, headers)
        assert request(client, "GET", "/mentor/conversations", headers=headers) == []
        first = ask(client, headers, "How do I write a CV?")
        old = first["conversation_id"]
        ask(client, headers, "And the interview?", conversation_id=old)
        new = ask(client, headers, "س" * 200)["conversation_id"]

        listed = request(client, "GET", "/mentor/conversations", headers=headers)
        assert [(row["id"], row["title"]) for row in listed] == [(new, "س" * 80), (old, "How do I write a CV?")]
        messages = request(client, "GET", f"/mentor/conversations/{old}/messages", headers=headers)
        assert [row["sender"] for row in messages] == ["student", "mentor", "student", "mentor"]
        assert messages[0]["content"] == "How do I write a CV?" and messages[0]["reply"] is None
        assert messages[1]["reply"] == first

        other, _ = sign_in(client, "other@example.com")
        assert request(client, "GET", "/mentor/conversations", headers=other) == []
        error = request(client, "GET", f"/mentor/conversations/{old}/messages", 404, headers=other)["error"]
        assert error["code"] == "conversation_not_found"


def test_explanation_returns_the_stored_reason(database_url):
    with mentor_client(database_url) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        reply = ask(client, headers)
        path = f"/mentor/explanation?messageId={reply['message_id']}"
        assert request(client, "GET", path, headers=headers) == {
            "message_id": reply["message_id"], "reason": reply["reason"]}
        student_message = f"/mentor/explanation?messageId={reply['message_id'] - 1}"
        error = request(client, "GET", student_message, 404, headers=headers)["error"]
        assert error["code"] == "message_not_found"
        other, _ = sign_in(client, "other@example.com")
        request(client, "GET", path, 404, headers=other)


def test_mentor_gives_general_guidance_when_student_data_cannot_be_read(database_url, monkeypatch):
    def broken(*_args):
        raise RuntimeError("cannot read")

    monkeypatch.setattr("app.mentor.load_student_data", broken)
    llm = FakeLLM()
    with mentor_client(database_url, llm) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        assert ask(client, headers)["source"] == "llm"
        assert "Backend Development" not in llm.prompts[0]
        llm.fail = True
        assert ask(client, headers, "How do I prepare for an interview?")["source"] == "fallback"


def test_mentor_reads_the_students_current_data(database_url):
    llm = FakeLLM()
    with mentor_client(database_url, llm) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        assert ask(client, headers)["next_step"] is None
        data = student_data(llm.prompts[-1])
        assert data["skills"] == [] and data["gaps"] == [] and data["roadmap"] == []
        assert data["track"] == "Backend Development" and data["market"] == "both"

        plan = request(client, "POST", "/roadmaps", headers=headers)
        step = plan["focus_step"]
        assert ask(client, headers)["next_step"] == f"Learn {step['name']}"
        request(client, "PATCH", f"/roadmaps/current/steps/{step['id']}", headers=headers,
                json={"status": "completed"})
        ask(client, headers)
        data = student_data(llm.prompts[-1])
        assert step["name"] in data["skills"] and data["gaps"]
        assert {"skill": step["name"], "status": "COMPLETED", "target_date": step["target_date"]} in data["roadmap"]

        onboard(client, headers, "frontend")
        assert ask(client, headers)["next_step"] is None  # the roadmap belongs to the old career
        assert student_data(llm.prompts[-1])["roadmap"] == []


def test_sync_embeds_only_what_changed(database_url):
    with start_client(database_url, 4) as client:
        factory = client.app.state.session_factory
        assert sync_knowledge_base(factory, ENTRIES, FakeEmbedder()) == {"embedded": 3, "unchanged": 0, "removed": 0}
        embedder = FakeEmbedder()
        assert sync_knowledge_base(factory, ENTRIES, embedder)["unchanged"] == 3
        assert embedder.embedded == 0
        edited = KBEntry("cv-1", "How do I write a CV?", "Keep the CV to one page.", source_name="s", source_url="u")
        assert sync_knowledge_base(factory, [edited, ENTRIES[1]], embedder) == {
            "embedded": 1, "unchanged": 1, "removed": 1}
        with factory() as db:
            assert set(db.scalars(select(KnowledgeBaseEntry.id))) == {"cv-1", "git-1"}
            assert set(db.scalars(select(KnowledgeBaseChunk.entry_id))) == {"cv-1", "git-1"}
            assert db.get(KnowledgeBaseEntry, "cv-1").content == "Keep the CV to one page."


@pytest.mark.parametrize("question", ["git branches", "write a cv", "cv للمبتدئين", "interview sql", "weather"])
def test_database_search_gives_the_same_result_as_the_in_memory_search(database_url, question):
    with start_client(database_url, 4) as client:
        factory = client.app.state.session_factory
        sync_knowledge_base(factory, ENTRIES, FakeEmbedder())
        stored = DatabaseRetriever(factory, FakeEmbedder())
        assert stored.retrieve(question) == RAGService(ENTRIES, embedder=FakeEmbedder()).retrieve(question)


def test_vectors_from_another_model_are_not_used(database_url):
    with start_client(database_url, 4) as client:
        factory = client.app.state.session_factory
        sync_knowledge_base(factory, ENTRIES, FakeEmbedder())
        other = FakeEmbedder()
        other.model_name = "fake/another-model"
        assert DatabaseRetriever(factory, other).retrieve("git branches") == []
