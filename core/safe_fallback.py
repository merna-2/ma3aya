"""Safe fallback builder (M6).

Used when the LLM is unavailable or its reply fails validation twice
(Sequence 7: "says the conversation is limited for now + deterministic cards
from stored data, requires_confirmation = false").

Built ONLY from stored data: the student's profile and, when one was retrieved, the
best matching knowledge entry (also stored, sourced data). Deterministic, never false,
never fails. The score appears only after a real CV was analyzed (cold-start rule),
always with the mandatory wording and the Bias & Fairness statement.

Knowledge entry card: in English, the best entry as written. In Arabic, only when that
entry's Arabic translation (content_ar) has been reviewed by a person: an Arabic reply
must never switch to English text (reply-language rule), and an unreviewed draft is not
shown verbatim. Mark a reviewed row content_ar_status = "reviewed" in KB_Entries.csv.
"""
from core.messages import MESSAGES, SCORE_WORDING
from core.schemas import Card, MentorReply, StudentData


def _guide_entry(entries, language):
    """(id, title, text) of the knowledge entry to show, or None.

    English: the best entry as written. Arabic: only an entry whose Arabic translation a
    person has reviewed (text_ar_status "reviewed"): the fallback shows text verbatim,
    with no model in between to catch a translation error."""
    entries = list(entries or ())
    if not entries:
        return None
    best = entries[0]  # retrieval returns the best match first
    if language == "en":
        return best.id, best.title, best.text
    if (language == "ar" and getattr(best, "text_ar", "")
            and getattr(best, "text_ar_status", "") == "reviewed"):
        title = (getattr(best, "title_ar", "") or "").split("|")[0].strip() or best.title
        return best.id, title, best.text_ar
    return None


def build_safe_reply(
    student: StudentData,
    reason="llm_unavailable",
    language="en",
    data_available=True,
    entries=(),
) -> MentorReply:
    """Never raises for valid StudentData. The reply always carries the disclaimer.

    data_available=False means the stored profile could not be READ right now (it may
    well exist). The reply says exactly that, and does not send the student to
    onboarding as if they were new.
    """
    m = MESSAGES.get(language, MESSAGES["en"])
    language = language if language in MESSAGES else "en"
    guide = _guide_entry(entries, language)
    guide_id, guide_title, guide_text = guide if guide else (None, None, None)
    guide_card = [Card(title=f"{m['card_guide']}: {guide_title}", text=guide_text)] if guide else []

    if not data_available:
        parts = [m["data_unavailable"]] + ([m["kb_intro"]] if guide else [])
        return MentorReply(
            intent="safe_fallback",
            context_used=[guide_id] if guide else [],
            recommendation=" ".join(parts),
            reason=m["note_" + reason],
            next_actions=list(m["retry_actions"]),
            requires_confirmation=False,
            disclaimer=m["disclaimer"],
            cards=guide_card,
            grounded=guide is not None,
            language=language,
            source="fallback",
            fallback_reason=reason,
        )

    cards, used, profile_parts = [], [], []
    score = student.shown_score

    if score is not None:
        cards.append(Card(title=m["card_score"], text=SCORE_WORDING.format(score=score)))
        used.append("readiness")
    if student.gaps:
        top = ", ".join(student.gaps[:3])
        profile_parts.append(m["gaps"].format(gaps=top))
        cards.append(Card(title=m["card_gaps"], text=top))
        used.append("gaps")
    if student.next_step:
        cards.append(Card(title=m["card_next"], text=student.next_step))
        used.append("next_step")

    has_profile = bool(used)
    # "here is a summary of your saved profile" only when there IS a saved profile to show
    parts = [m["limited"] if has_profile else m["limited_short"]]
    if guide:
        parts.append(m["kb_intro"])
        cards = guide_card + cards
        used.append(guide_id)
    parts += profile_parts

    next_actions = [student.next_step] if student.next_step else []
    if not has_profile:  # nothing stored yet: onboarding path, never a blank or an error
        parts.append(m["no_data"])
        next_actions = list(m["onboarding_actions"])

    return MentorReply(
        intent="safe_fallback",
        context_used=used,
        recommendation=" ".join(parts),
        reason=m["note_" + reason],
        next_actions=next_actions,
        requires_confirmation=False,
        readiness_score=score,
        next_step=student.next_step,
        fairness_statement=student.fairness_statement if score is not None else None,
        disclaimer=m["disclaimer"],
        cards=cards,
        grounded=guide is not None,
        language=language,
        source="fallback",
        fallback_reason=reason,
    )
