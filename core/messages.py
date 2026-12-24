"""Fixed, student-facing wording (English / Arabic) used by the safe fallback and
by the engine. Arabic UI uses Western digits (0-9), as the spec requires.

The Bias & Fairness statement and the readiness next step are NOT here: they come
from the readiness engine's approved catalog, in the reply language
(core.readiness_texts). Only the score wording stays in English in both languages.

Arabic copy follows the same rules as that catalog: neutral form (no gendered
imperatives or second-person verbs) and no chance/probability wording
(tests/test_mentor_readiness_texts.py checks it).
"""

SCORE_WORDING = "Employability Score: {score:g}/100"  # mandatory wording, any language

MESSAGES = {
    "en": {
        "limited": "Our conversation is limited for now, so here is a summary of your saved profile.",
        "limited_short": "Our conversation is limited for now.",
        "kb_intro": "Here is a short guide related to your question.",
        "card_guide": "Related guide",
        "gaps": "The most important skills to work on are: {gaps}.",
        "next_step": "Your next step: {step}.",
        "no_data": (
            "I don't have enough data about your profile yet. Completing it "
            "(diagnostic assessment or CV upload) lets me give you personalized guidance."
        ),
        "onboarding_actions": ["Take the diagnostic assessment", "Upload your CV"],
        "data_unavailable": (
            "I can't read your saved profile right now, so I can't give you a personalized "
            "answer. Your data is safe; please try again in a few minutes."
        ),
        "retry_actions": ["Try again in a few minutes"],
        "card_score": "Your current readiness profile",
        "card_gaps": "Skills to work on",
        "card_next": "Next step",
        "note_llm_unavailable": "(Automatic reply: the AI assistant is temporarily unavailable.)",
        "note_invalid_reply": (
            "(Automatic reply: a reliable personalized answer could not be generated, "
            "so this is a summary of your saved data.)"
        ),
        "disclaimer": "This is guidance, not a guarantee of any hiring outcome.",
    },
    "ar": {
        "limited": "المحادثة محدودة حاليًا، لذلك هذا ملخص من بياناتك المحفوظة.",
        "limited_short": "المحادثة محدودة حاليًا.",
        "kb_intro": "هذا دليل قصير متعلق بسؤالك.",
        "card_guide": "دليل متعلق بسؤالك",
        "gaps": "أهم المهارات المقترح العمل عليها: {gaps}.",
        "next_step": "خطوتك التالية: {step}.",
        "no_data": (
            "لا تتوفر لديّ بيانات كافية عن ملفك بعد. إكماله (التقييم التشخيصي أو رفع "
            "السيرة الذاتية) يتيح لي إرشادك بشكل مخصص."
        ),
        "onboarding_actions": ["بدء التقييم التشخيصي", "رفع السيرة الذاتية (CV)"],
        "data_unavailable": (
            "لا أستطيع قراءة ملفك المحفوظ حاليًا، لذلك لا يمكنني إعطاؤك إجابة مخصصة. "
            "بياناتك محفوظة؛ يُرجى المحاولة مرة أخرى بعد بضع دقائق."
        ),
        "retry_actions": ["المحاولة مرة أخرى بعد بضع دقائق"],
        "card_score": "ملف جاهزيتك الحالي",
        "card_gaps": "مهارات مقترح العمل عليها",
        "card_next": "الخطوة التالية",
        "note_llm_unavailable": "(رد تلقائي: المساعد الذكي غير متاح مؤقتًا.)",
        "note_invalid_reply": (
            "(رد تلقائي: تعذّر إنشاء إجابة شخصية موثوقة، لذلك هذا ملخص لبياناتك المحفوظة.)"
        ),
        "disclaimer": "هذا إرشاد وليس ضمانًا لأي نتيجة توظيف.",
    },
}
