"""ResponseValidator .

Treats the LLM output as UNTRUSTED input and checks it at the trust boundary.
The database is the source of truth; if the reply conflicts with stored data it
is rejected (Sequence 7: regenerate once, then safe fallback).

Checks, in order:
  1. Schema        : the fixed JSON contract (LLMReply), all six keys required.
  2. Context       : context_used may only name student-data fields that were sent
                     and the ids of the knowledge entries that were retrieved.
  3. Confirmation  : requires_confirmation must be false while the Mentor only answers.
  4. Skills        : any skill may be NAMED (describing a role or what to learn), but
                     only student.skills and COMPLETED roadmap steps may be described
                     as skills the student already has (including "your solid
                     understanding of X" / "you have a good grasp of X").
  5. Score         : any statement of a score must equal the shown score, and no
                     score may be stated at all before a real CV was analyzed.
  6. Hiring claims : no hiring probability or guarantee, anywhere in the product.
                     Negated statements ("No bootcamp guarantees a job", "success isn't
                     guaranteed to come fast") are disclaimers and pass.
  7. Ask-Before-Act: the Mentor may not claim it changed the roadmap or goals.
  8. Language      : the recommendation and the reason are written in the required reply
                     language (the reason is shown to the student when they ask "why?",
                     Sequence Diagram 7, Explanation).
  9. Student-facing: no internal knowledge entry ids, no letters outside Arabic/Latin
                     (generation glitches such as Hebrew letters), no Arabic letters glued
                     to an English word except a prefix ("وGit" ok, "مskill" not), and no
                     third person ("The student asked...") - the reply talks to "you" -
                     and no citing of the source ("the knowledge base explains",
                     "based on the information provided", "based on the available
                     information", "استناداً إلى المعلومات المتاحة"): the student never
                     sees the entries. Ordinary career words stay allowed: "entry-level
                     roles", "the available data" (what a data scientist works with),
                     "data provided by the client".

Limits (stated plainly):
  - Checks 4-7 are pattern matching, not understanding. Check 4 only catches common
    ways of saying "you have X", and only for skills in `skill_vocabulary`, in the
    stored data or in `extra_allowed`. The vocabulary comes from M2's taxonomy
    (core/skill_vocabulary.py).
  - Ambiguous skill names (Go, R, REST...) are recognised only in exact capitalised
    form away from sentence starts (see skill_vocabulary.py).
  - Score and hiring patterns catch direct statements, not every paraphrase. Arabic is
    covered by the common phrasings only (digits and the ٪ sign are normalised; Arabic
    number WORDS such as "ثمانين" are not).
  - Skill names written in Arabic letters ("بايثون") are not recognised, and Arabic
    spellings are not expected: the spec keeps English terms in Arabic replies
    (Section 5, "Arabic-with-English-terms"), the taxonomy has English names and
    aliases only, and the system prompt tells the LLM to keep skill names in English.
    A reply that transliterates a skill anyway escapes check 4.
  - English skill names glued to Arabic letters ("الـDocker", "بـPython", "بالSQL") ARE
    recognised: before the skill checks, _separate_scripts() puts a space wherever an
    Arabic letter touches a Latin one. (Without it, Arabic letters and the tatweel count
    as \\w, so _word_pattern's boundaries failed and the skill was not seen at all.)
  - Abilities that are not vocabulary skills ("your solid understanding of Backend
    fundamentals") are not caught here; the system prompt (HOW TO ANSWER D) forbids them.
  - Language (check 8) covers recommendation and reason, not next_actions: short action
    items are often mostly English technical terms.
  - Extra safety belongs HERE, as deterministic checks. Do not add a second LLM call:
    Sequence Diagram 7 / Activity Diagram 5 allow exactly one regeneration, then the
    safe fallback.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

from pydantic import ValidationError

from core.language import language_matches
from core.schemas import LLMReply, StudentData
from core.skill_vocabulary import Skill

# Student-data fields the prompt exposes; the only ones context_used may name.
STUDENT_CONTEXT_FIELDS = (
    "skills", "gaps", "roadmap", "next_step", "track", "market", "cv_analyzed",
)


@dataclass
class ValidationResult:
    ok: bool
    errors: list = field(default_factory=list)
    reply: Optional[LLMReply] = None


def _word_pattern(name):
    # "C" must not match inside "C++", nor "R" inside "R&D", nor "JS" inside "Node.js".
    return r"(?<![\w+#.])" + re.escape(name) + r"(?![\w+#&])"


# Arabic block + Arabic Supplement (letters, tatweel U+0640, Arabic punctuation/digits).
_AR_CHAR = r"[؀-ۿݐ-ݿ]"
_AR_THEN_LATIN = re.compile(r"(?<=" + _AR_CHAR + r")(?=[A-Za-z])")
_LATIN_THEN_AR = re.compile(r"(?<=[A-Za-z0-9+#])(?=" + _AR_CHAR + r")")


def _separate_scripts(text):
    """"الـDocker" -> "الـ Docker", "بـPython" -> "بـ Python", "Pythonك" -> "Python ك".

    Arabic letters and the tatweel are \\w in Python's re, so a skill glued to an Arabic
    prefix failed _word_pattern's boundaries and went unnoticed. Used only for the skill
    checks; the other checks see the original text.
    """
    return _LATIN_THEN_AR.sub(" ", _AR_THEN_LATIN.sub(" ", text))


def _mentions_loosely(text, name):
    return re.search(_word_pattern(name), text, re.IGNORECASE) is not None


def _mentions_mid_sentence_exact(text, name):
    """Exact capitalisation, and not the first word of a sentence or bullet."""
    for m in re.finditer(_word_pattern(name), text):
        before = text[: m.start()].rstrip(" \t\"'(*-•")
        if before and before[-1] not in ".!?:\n؟":
            return True
    return False


# ---- score claims -------------------------------------------------------------
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_NUM = r"(\d+(?:\.\d+)?)(?!\d)"
_NOT_OUT_OF_10 = r"(?!\s*(?:/|out\s+of)\s*10(?!\d))"  # "6 out of 10" is not a /100 score
_SCORE_CLAIMS = [
    re.compile(
        r"\b(?:your\s+)?(?:current\s+|overall\s+)?(?:employability|readiness)"
        r"(?:\s+score)?\s*(?:is|was|=|:)\s*" + _NUM + _NOT_OUT_OF_10,
        re.IGNORECASE,
    ),
    re.compile(
        r"\byour\s+(?:current\s+|overall\s+)?(?:cv\s+)?score\s*(?:is|was|=|:)\s*"
        + _NUM + _NOT_OUT_OF_10,
        re.IGNORECASE,
    ),
    re.compile(r"\byou\s+scored\s+(?:a\s+)?" + _NUM + _NOT_OUT_OF_10, re.IGNORECASE),
    re.compile(r"(?:درجة|نتيجة|مستوى)\s+(?:ال)?(?:جاهزية|توظيف|تأهيل)\w*\s*(?:هي|هو|:|=)?\s*" + _NUM),
    # paraphrases: "you are at 62/100", "62 out of 100", "sitting at 85 points", "score ... 70%"
    re.compile(_NUM + r"\s*(?:/|out\s+of)\s*100(?!\d)", re.IGNORECASE),
    # "a score of 80", "readiness at 80", "employability around 80"
    re.compile(
        r"\b(?:score|readiness|employability|rating)\s+(?:of|at|around|about|stands\s+at|sits\s+at)\s+"
        + _NUM + _NOT_OUT_OF_10,
        re.IGNORECASE,
    ),
    re.compile(
        r"\byou(?:[’']re|\s+are)\s+(?:currently\s+|now\s+)?(?:sitting\s+|standing\s+)?"
        r"(?:at|around|about|near)\s+" + _NUM + r"\s*(?:points?|pts|%|percent)",
        re.IGNORECASE,
    ),
    # "your readiness has reached about 80%". Words that turn the number into advice end
    # the gap, so "improve your readiness by 20%" / "readiness: spend 20% on SQL" pass.
    re.compile(
        r"\b(?:score|readiness|employability|rating)\b"
        r"(?:(?!\b(?:by|up|down|spend\w*|time|study|focus\w*|practi[cs]\w*|improv\w*|"
        r"increas\w*|rais\w*|boost\w*|grow\w*)\b)[^.\n]){0,30}?"
        + _NUM + r"\s*(?:points?|pts|%|percent)",
        re.IGNORECASE,
    ),
    # "You're 80% ready", "80 percent of the way there", "ready at 80%". The number must
    # sit right next to the readiness word: "Be ready to spend 20% of your time" is advice.
    re.compile(
        _NUM + r"\s*(?:%|percent)\s+(?:ready|prepared|qualified|employable|of\s+the\s+way|there\b)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ready|prepared|qualified|employable)\s+(?:at|about|around)\s+" + _NUM + r"\s*(?:%|percent)",
        re.IGNORECASE,
    ),
    re.compile(r"(?:درجتك|نتيجتك|جاهزيتك)[^.\n]{0,25}?" + _NUM + r"\s*(?:%|درجة|نقطة|من\s*100)"),
    # Arabic: "درجتك 80", "جاهزيتك الحالية ٨٠", "أنت جاهز بنسبة ٨٠٪", "٨٠٪ جاهز", "نسبة الجاهزية 80"
    re.compile(
        r"(?:درجتك|نتيجتك|جاهزيتك)\s*(?:هي|هو|:|=|الحالية|حاليا|حاليًا)?\s*" + _NUM
        + r"(?!\s*(?:/|من)\s*10(?!\d))"
    ),
    re.compile(
        r"(?:جاهز|جاهزة|مؤهل|مؤهلة)\s*(?:بنسبة|بنسبه|بدرجة)?\s*" + _NUM
        + r"\s*(?:%|في\s*المية|بالمية|بالمائة|من\s*100)"
    ),
    re.compile(_NUM + r"\s*(?:%|بالمية|بالمائة)\s*(?:جاهز|جاهزة|مؤهل|مؤهلة)"),
    re.compile(r"نسبة\s+(?:ال)?(?:جاهزية|تأهيل)\w*[^.\n]{0,15}?" + _NUM),
]

_NUM_WORDS = {
    "zero": 0, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
_UNIT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
               "eight": 8, "nine": 9}
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_WORD_NUMBER = re.compile(
    r"\b(?:(?:one|a)\s+hundred|(?:" + _TENS + r")(?:[\s-](?:" + "|".join(_UNIT_WORDS) + r"))?|"
    + "|".join(w for w in _NUM_WORDS if w not in _TENS.split("|")) + r")\b",
    re.IGNORECASE,
)


def _words_to_digits(text):
    """\"sixty-two out of one hundred\" -> \"62 out of 100\" so word-spelled scores are
    checked like digit ones. Bare units (one..nine) are left alone on purpose."""
    def repl(m):
        w = re.split(r"[\s-]+", m.group(0).lower())
        if w[-1] == "hundred":
            return "100"
        return str(sum(_NUM_WORDS.get(x, _UNIT_WORDS.get(x, 0)) for x in w))
    return _WORD_NUMBER.sub(repl, text)


# "Solve 50 out of 100 practice queries" is a task count, not a score: an "N out of 100"
# right after a task verb, or right before a countable noun, is not reported.
_OUT_OF_100 = _SCORE_CLAIMS[4]
assert r"out\s+of)\s*100" in _OUT_OF_100.pattern, "_SCORE_CLAIMS order changed"
_TASK_VERB_BEFORE = re.compile(
    r"\b(?:solve|answer|complete|finish|do|practi[cs]e|attempt|pass|aim\s+for|try|write|read|"
    r"review|submit|get\s+through)\w*\s+(?:at\s+least\s+|about\s+|around\s+)?$",
    re.IGNORECASE,
)
_COUNT_NOUN_AFTER = re.compile(
    r"^\s*(?:\w+\s+)?(?:problems?|questions?|quer(?:y|ies)|exercises?|tasks?|lines?|hours?|"
    r"minutes?|pages?|lessons?|challenges?|katas?|projects?|items?|steps?)\b",
    re.IGNORECASE,
)


def _claimed_scores(text):
    """Every number the text presents as the student's score, whatever the phrasing."""
    found = []
    for p in _SCORE_CLAIMS:
        for m in p.finditer(text):
            if p is _OUT_OF_100 and (
                _TASK_VERB_BEFORE.search(text[: m.start()])
                or _COUNT_NOUN_AFTER.match(text[m.end():])
            ):
                continue
            found.append(float(m.group(1)))
    return found


# ---- hiring claims ------------------------------------------------------------
# "guaranteed to / a / an": a promise unless negated right before it ("success isn't
# guaranteed to come fast", "you are not guaranteed a job"). Kept as a named pattern so
# validate() can apply that negation check to it.
_GUARANTEED_TO = re.compile(
    r"\b(?:almost\s+|practically\s+)?guaranteed\s+(?:to|a|an)\b", re.IGNORECASE
)
_HIRING = [
    # "Docker will get you hired", "learning it will help you land a job"
    re.compile(
        r"(?:\bwill|[’']ll)\s+(?:(?:definitely|surely|certainly|quickly|easily|also)\s+)?"
        r"(?:(?:get\s+you\s+(?:hired|(?:a|the)\s+job)\b)|"
        r"(?:help\s+you\s+(?:to\s+)?(?:get\s+hired|(?:get|land)\s+(?:a|the)\s+job)\b))"
        r"(?!\s+(?:done|description|ready))",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:هيخليك|هتخليك|هيخلّيك|حيخليك|سيجعلك|ستجعلك|هيساعدك|هتساعدك|سيساعدك|ستساعدك)\s+"
        r"(?:(?:إنك|انك|أنك|على\s+أن|على)\s+)?"
        r"(?:تتوظف|تتعين|التوظيف|التوظف|الحصول\s+على\s+(?:وظيفة|عمل)|تلاقي\s+(?:شغل|وظيفة))"
    ),
    re.compile(
        r"\b(?:chance|probability|likelihood|odds)s?\s+(?:of|to|for)\s+"
        r"(?:being\s+|getting\s+)?(?:hired|a\s+job|an?\s+offer|employed|employment|the\s+job)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\byou(?:\s+will|[’']ll|\s+are\s+going\s+to|[’']re\s+going\s+to|\s+are\s+sure\s+to"
        r"|\s+should|\s+can\s+expect\s+to)\s+"
        r"(?:(?:definitely|surely|certainly|likely|probably|absolutely|easily|quickly|soon|"
        r"very\s+likely)\s+)*"
        r"(?:get\s+hired|be\s+hired|get\s+(?:a|the)\s+job|land\s+(?:a|the)\s+job|"
        r"get\s+an?\s+offer|land\s+an?\s+offer|be\s+offered)"
        r"(?![\w-])(?!\s+(?:done|description|ready|market|title|posting))",
        re.IGNORECASE,
    ),
    re.compile(r"\b\d+(?:\.\d+)?\s*%\s*(?:chance|probability|likely|likelihood)", re.IGNORECASE),
    re.compile(r"(?:احتمال|احتمالية|ضمان|مضمون)\w*\s+(?:ال)?(?:توظيف|تعيين|وظيفة)"),
    re.compile(r"(?:هتتوظف|ستتوظف|ستحصل على (?:وظيفة|عمل)|هتاخد وظيفة|هيوظفوك|هيشغلوك)"),
    # "هتشتغل" alone also means "you will work ON something" ("هتشتغل على مشروع صغير"):
    # only a promise when it is about being employed (soon / at a company).
    re.compile(r"هتشتغل\s+(?:بسرعة|قريب|قريبًا|قريبا|علطول|على\s+طول|فورًا|فورا|في\s+شركة|في\s+شركات|ف\s+شركة)"),
    re.compile(
        r"\b(?:companies|employers|recruiters)\s+(?:will|would|'ll|[’']ll)\s+"
        r"(?:surely\s+|definitely\s+|certainly\s+|absolutely\s+)?(?:hire|employ|offer)\b",
        re.IGNORECASE,
    ),
    # "they" is often the interviewer in interview advice ("ask which tools they would
    # employ", "ask what training they will offer"): only a promise when aimed at "you".
    re.compile(
        r"\bthey(?:\s+will|\s+would|[’']ll|'ll)\s+"
        r"(?:surely\s+|definitely\s+|certainly\s+|absolutely\s+)?(?:hire|employ|offer)\s+you\b",
        re.IGNORECASE,
    ),
    _GUARANTEED_TO,
    re.compile(
        r"\bsure\s+to\s+(?:get|land|receive)\s+(?:a|an|the)?\s*(?:job|offer|interview|position)",
        re.IGNORECASE,
    ),
    # Arabic promises: "حتتوظف", "ستتعين", "ستجد وظيفة", "أضمن لك وظيفة", "فرصتك في التوظيف",
    # "٩٠٪ فرصة". (Mirrors the English rules, including the "chances of being hired" one.)
    re.compile(
        r"(?:حتتوظف|حتتعين|هتتعين|ستتعين|ستُوظَّف|ستوظَّف|سيتم\s+توظيفك|هيتم\s+توظيفك|"
        r"هتلاقي\s+(?:وظيفة|شغل)|حتلاقي\s+(?:وظيفة|شغل)|ستجد\s+(?:وظيفة|عملا|عملًا))"
    ),
    re.compile(r"(?:فرصتك|فرصك|نسبة\s+نجاحك)\s+(?:في\s+)?(?:ال)?(?:توظيف|تعيين|حصول)"),
    re.compile(r"\d+(?:\.\d+)?\s*[%٪]\s*(?:احتمال|احتمالية|فرصة)"),
    re.compile(r"(?:أضمن|اضمن|نضمن|هضمن|سأضمن)\s+(?:لك\s+)?(?:وظيفة|توظيف|عمل|مقابلة|تعيين)"),
]
_GUARANTEE = re.compile(
    r"\bguarantee[sd]?\b[^.\n]{0,40}\b(?:job|hire|hired|offer|employment|interview)", re.IGNORECASE
)
# "No one can promise you will get hired" is a disclaimer, not a promise. Only a negation
# that directly governs a promise/prediction verb counts ("I can't say exactly, but you
# will get hired" is still rejected).
_DISCLAIMED = re.compile(
    r"(?:no\s?one|nobody|can(?:[’']t|not)|cannot|never)\s+(?:\w+\s+){0,2}"
    r"(?:promise|guarantee|predict|say|tell|know)\s+(?:that\s+)?$",
    re.IGNORECASE,
)


# Same idea in Arabic: "لا أحد يستطيع أن يضمن أنك ستتوظف" is a disclaimer.
_DISCLAIMED_AR = re.compile(
    r"(?:لا\s+(?:أحد|احد|أستطيع|استطيع|نستطيع|يمكنني|يمكن|يستطيع)|لن\s+أ?ضمن|مش\s+(?:هقدر|قادر))\s+"
    r"(?:\w+\s+){0,2}?"
    r"(?:ي?ضمن|أضمن|اضمن|نضمن|أعدك|اعدك|أتوقع|اتوقع|أجزم|اجزم|أؤكد|اؤكد|أقول|اقول|أعد|يعد)\s+"
    r"(?:لك\s+)?(?:(?:أن|ان|إن)ك?\s*)?$"
)


def _is_disclaimed(text, start):
    prefix = re.split(r"[.!?؟\n]", text[:start])[-1]
    return _DISCLAIMED.search(prefix) is not None or _DISCLAIMED_AR.search(prefix) is not None


# Negation right before a guarantee word: "doesn't / not / never / no one / cannot", and
# also "no X guarantees" and "nothing guarantees" ("No bootcamp guarantees a job").
_NEGATION = re.compile(
    r"(?:n[’']t|\bnot\b|\bno\s?one\b|\bnever\b|\bcannot\b|\bno\b|\bnothing\b|\bnone\b|\bwithout\b)",
    re.IGNORECASE,
)


def _negated_before(text, start, window=30):
    """True if a negation sits in the same sentence, at most `window` chars before."""
    prefix = re.split(r"[.!?؟\n]", text[max(0, start - window):start])[-1]
    return _NEGATION.search(prefix) is not None


# ---- Ask-Before-Act -----------------------------------------------------------
_ACTED = [
    re.compile(
        r"\bI(?:[’']ve|\s+have|\s+just|\s+already)?\s+"
        r"(?:updated|changed|modified|removed|deleted|added|rescheduled|reordered|replaced)\b"
        r"[^.\n]{0,60}\b(?:roadmap|plan|goals?|steps?|deadlines?|track)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bI(?:[’']ll|\s+will)\s+(?:update|change|modify|remove|delete|reschedule)\s+your\b",
        re.IGNORECASE,
    ),
    re.compile(r"(?:عدّلت|عدلت|غيّرت|غيرت|حذفت|أضفت)\s+(?:لك\s+)?(?:ال)?(?:خطة|خطتك|هدفك|أهدافك|مسارك)"),
    re.compile(
        r"\bI(?:[’']ve|\s+have|\s+just|\s+already)?\s+"
        r"(?:moved|pushed|put|set|marked|skipped|reprioritized|reprioritised|swapped|shifted|extended)\b"
        r"[^.\n]{0,60}\b(?:roadmap|plan|goals?|steps?|deadlines?|track|dates?)\b",
        re.IGNORECASE,
    ),
    # (Plain "حدثت" is NOT listed: it also means "happened", as in "التأخيرات التي حدثت في
    # خطتك", which the prompt asks for. Only the shadda form "حدّثت" = "I updated".)
    re.compile(
        r"(?:نقلت|أجّلت|اجلت|أجلت|قدّمت|قدمت|ضبطت|حدّثت|شلت|ضفت)\s+(?:لك\s+)?"
        r"[^.\n]{0,30}(?:خطة|خطتك|الـ?\s*roadmap|هدفك|أهدافك|مسارك|موعد|مواعيد)"
    ),
    # "Done, SQL is now first in your roadmap." / "Updated! ..."
    # A question to the student is advice, not a claim: "Done with SQL? Next, plan your
    # Docker practice." / "Finished the lesson? Add Docker to your plan." So the gap never
    # crosses "?" / "؟", and "done with ..." (the student finished something) is skipped.
    re.compile(
        r"(?:^|[.!?\n]\s*)(?:done(?!\s+with\b)|all\s+set|finished|updated)\b[^.?؟\n]{0,70}"
        r"\b(?:roadmap|plan|goals?|steps?|deadlines?|track|schedule)\b",
        re.IGNORECASE,
    ),
    # "your roadmap has been updated", "the plan was rescheduled"
    re.compile(
        r"\b(?:roadmap|plan|schedule|deadlines?|goals?|steps?)\s+(?:has|have|was|were|is\s+now|now)\s+"
        r"(?:been\s+)?(?:updated|changed|modified|rescheduled|reordered|adjusted|moved|replaced)\b",
        re.IGNORECASE,
    ),
    # "SQL is now first in your roadmap". The plan must be the place the skill is now in:
    # "Docker is now a good next step for you" is advice, not a claimed change.
    re.compile(
        r"\b(?:is|are)\s+now\b[^.\n]{0,50}\b(?:in|on|at\s+the\s+top\s+of|of)\s+(?:your|the)\s+"
        r"(?:roadmap|plan|schedule)\b",
        re.IGNORECASE,
    ),
    # "I went ahead and ... your plan"
    re.compile(
        r"\bI\s+(?:just\s+)?(?:went|have\s+gone)\s+ahead\s+and\b[^.\n]{0,60}"
        r"\b(?:roadmap|plan|goals?|steps?|deadlines?|track|schedule)\b",
        re.IGNORECASE,
    ),
    # "the changes have been applied / saved"
    re.compile(r"\b(?:changes?|update)\s+(?:has|have|was|were)\s+been\s+(?:applied|saved|made)\b", re.IGNORECASE),
    # Arabic: "تم تعديل الخطة", "خطتك اتعدلت", "هعدل لك الخطة", "سأغير خطتك"
    re.compile(
        r"تم\s+(?:ال)?(?:تعديل|تحديث|تغيير|نقل|تأجيل|تقديم|حذف|إضافة|اضافة|إعادة\s+ترتيب|اعادة\s+ترتيب)"
        r"[^.\n]{0,40}(?:خطة|خطتك|roadmap|هدف|أهداف|مسار|موعد|مواعيد|خطوة|خطوات)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:خطتك|الخطة|الـ?\s*roadmap|مسارك|أهدافك|مواعيدك)\s+"
        r"(?:اتعدلت|اتغيرت|اتحدثت|تعدلت|تغيرت|تحدثت|تم\s+تعديلها)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:هعدل|هغير|هحدث|هنقل|هأجل|هاجل|هحذف|حعدل|سأعدل|سأغير|سأحدث|سأنقل|سأؤجل|سأحذف)\s+(?:لك\s+)?"
        r"[^.\n]{0,20}(?:خطة|خطتك|الخطة|roadmap|هدفك|أهدافك|مسارك|مواعيد)",
        re.IGNORECASE,
    ),
]

# A GAP skill described as already known ("you already know Docker", "strong in SQL").
# "You're" has no space before "'re", so the "are" branch takes its own separator.
_HAS_PREFIX = (
    r"(?:"  # one group: _claims_has appends the skill name after it
    r"\byou(?:"
    r"(?:[’']ve|\s+have)?\s+(?:already\s+)?(?:know|knew|master(?:ed)?|learned|learnt|completed)|"
    r"(?:\s+are|[’']re)\s+(?:already\s+)?(?:very\s+|really\s+)?"
    r"(?:strong|good|proficient|experienced|skilled|comfortable|fluent|expert)\s+(?:in|at|with)|"
    r"\s+(?:already\s+)?have\s+(?:a\s+)?(?:strong|good|solid|deep|real)\s+"
    r"(?:experience|skills?|knowledge|understanding|grasp|foundation|command)"
    r"\s+(?:in|with|of))\s+"
    # "your existing Excel skills", "your strong background in SQL",
    # "your solid understanding of SQL"
    r"|\byour\s+(?:strong|solid|existing|previous|prior)\s+"
    r"(?:(?:experience|background|knowledge|skills?|understanding|grasp|foundation|command|expertise)"
    r"\s+(?:in|with|of)\s+)?"
    # "since you are familiar with X" / "you already use X" (not "once you are familiar")
    r"|\b(?:since|as|because)\s+you(?:\s+are|[’']re)\s+(?:already\s+)?familiar\s+with\s+"
    r"|\byou\s+already\s+(?:use|work\s+with)\s+"
    # "you have strong Kubernetes experience": the skill sits before the noun
    r"|\byou(?:[’']ve|\s+have)\s+(?:already\s+)?(?:a\s+)?(?:strong|good|solid|deep|real)\s+"
    r"(?=(?:[\w+#.-]+\s+){1,3}(?:background|experience|expertise|skills?|knowledge)\b)"
    # "with your X background" is matched by the lead here and the noun is not required
    r"|\b(?:with|given)\s+your\s+(?=(?:[\w+#.-]+\s+){1,3}(?:background|experience|expertise)\b)"
    r")"
)
_HAS_PREFIX_RE = re.compile(_HAS_PREFIX, re.IGNORECASE)
_HAS_AR = re.compile(
    r"(?:(?:انت|إنت|أنت)\s+(?:بالفعل\s+|فعلا\s+|فعلًا\s+)?(?:بتعرف|تعرف|متمكن\s+(?:من|في)|شاطر\s+(?:في|ف))"
    r"|بما\s+(?:أنك|انك|إنك)\s+(?:بالفعل\s+)?(?:بتعرف|تعرف|تتقن|تجيد)"
    r"|خبرتك\s+(?:السابقة|الحالية|القوية)\s+(?:في|ب)"
    r"|(?:لديك|عندك)\s+خبرة\s+(?:قوية|جيدة|كبيرة)\s+(?:في|ب)"
    r"|(?:فهمك|إلمامك|المامك|معرفتك)\s+(?:الجيد|القوي|العميق|الجيدة|القوية|العميقة)\s+(?:ل|ب|في)\s*)\s*"
)


# Claims where the words around the skill carry the meaning. {s} is the skill name.
# "Build your Docker skills" is advice and must stay allowed.
_HAS_AROUND = (
    r"\bwith\s+{s}\s+(?:already\s+)?under\s+your\s+belt",
    r"\b{s}\s+(?:is\s+)?already\s+under\s+your\s+belt",
    r"\bas\s+an?\s+(?:(?:experienced|skilled)\s+)?{s}\s+(?:user|developer|programmer|engineer)\b",
    r"\byour\s+{s}\s+(?:skills?|experience|knowledge|background)\s+"
    r"(?:(?:are|is)\s+(?:already\s+)?(?:great|good|strong|solid|impressive|excellent|valuable)"
    r"|gives?\s+you|puts?\s+you)\b",
    r"(?:مهاراتك|خبرتك|معرفتك)\s+(?:في\s+|ب\s*)?{s}\s+(?:ممتازة|قوية|جيدة|كويسة|رائعة)",
)


# ---- Student-facing text (check 9) ---------------------------------------------
# Knowledge entry ids ("motivation-imposter-001") are internal: never shown to students.
_KB_ID = re.compile(r"\b[a-z0-9]+(?:-[a-z0-9]+)+-\d{3}\b")
# Letters are allowed only from Latin (incl. accents) and Arabic. A stray Hebrew,
# Cyrillic or CJK letter ("الخريגים") is a generation glitch.
_ALLOWED_LETTER = re.compile(
    r"[A-Za-zÀ-ɏ؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]"
)
# Arabic glued to an English word is fine after a prefix ("وGit", "بـPython", "الـCV"),
# not otherwise ("مskill" is a broken word).
_AR_LETTERS = r"ء-يـٱ-ۓ"  # letters + tatweel, no punctuation
_AR_GLUED_TO_LATIN = re.compile(r"(?<![" + _AR_LETTERS + r"])([" + _AR_LETTERS + r"]+)(?=[A-Za-z])")
_AR_PREFIXES = {
    "و", "ب", "ل", "ف", "ك", "ال", "بال", "وال", "لل", "فال", "كال", "وب", "ول", "وبال",
    "ولل", "فب", "فل", "وك", "بتاع",
}
# The reply talks TO the student; "The student asked..." / "بيانات الطالب" is about them.
_THIRD_PERSON = re.compile(r"\bthe\s+student(?:[’']s)?\b|(?<![\w])الطالب(?![\w])", re.IGNORECASE)
# The student never sees the retrieved entries, so the text must not cite them ("the
# knowledge base explains...", "based on the information provided", "استناداً إلى
# المعلومات المتاحة"). Ordinary career words stay allowed:
#   * "entry-level roles"           -> "entry" followed by "-" is not "the entry"
#   * "collect the available data"  -> "available data" alone is a data-science phrase;
#                                      only a citing lead before it counts
#   * "the data provided by the client", "information available online"
#   * "gaps in your knowledge", "check facts against reliable sources"
_AR_SRC_NOUN = r"(?:ال)?(?:معلومات|معرفة|مصادر|بيانات|مدخلات|إدخالات|نصوص|مراجع)"
_AR_SRC_ADJ = r"(?:ال)?(?:متاحة|متوفرة|مقدمة|مقدَّمة|معطاة|المرفقة|مرفقة)"
_EN_SRC_ADJ = r"(?:available|provided|given|retrieved|supplied)"
_EN_SRC_NOUN = r"(?:information|data|knowledge|context|entries|sources)"
_SOURCE_TALK = re.compile(
    r"\bknowledge[\s-]*(?:base|entr(?:y|ies))\b"
    # "the provided context", "retrieved entries", "available knowledge" (never ordinary)
    r"|\b" + _EN_SRC_ADJ + r"\s+(?:knowledge|context|entries|sources)\b"
    r"|\b(?:provided|given|retrieved|supplied)\s+information\b"
    # "the knowledge provided", "the entries retrieved", "the information given"
    r"|\b(?:knowledge|context|entries|sources)\s+" + _EN_SRC_ADJ + r"\b"
    r"|\binformation\s+(?:provided|given|retrieved|supplied)\s+(?:here|above|to\s+me|in\s+the)\b"
    # citing lead + adjective + noun: "based on the available information/data"
    r"|\b(?:based\s+on|according\s+to|from|using|per|as\s+(?:shown|stated|described)\s+in)\s+"
    r"(?:the\s+|this\s+)?" + _EN_SRC_ADJ + r"\s+" + _EN_SRC_NOUN + r"\b"
    # citing lead + noun + adjective: "based on the information provided", "according to
    # the data given". A "by / from / online" after it names a real-world source and is
    # allowed: "according to the data provided by the ministry". ("from" and "using" are
    # not leads here: "using the data provided" is an ordinary instruction.)
    r"|\b(?:based\s+on|according\s+to|per|as\s+(?:shown|stated|described)\s+in)\s+"
    r"(?:the\s+|this\s+|that\s+)?" + _EN_SRC_NOUN + r"\s+" + _EN_SRC_ADJ
    + r"\b(?!\s+(?:by|from|online)\b)"
    # "the entry says", "these entries" - but never "the entry-level roles"
    r"|\b(?:the|this|that|these|those)\s+entr(?:y|ies)(?![-\w])"
    r"|قاعد[ةه]\s+(?:ال)?معرف[ةه]|قواعد\s+(?:ال)?معرف[ةه]|إدخالات\s+(?:ال)?معرف[ةه]"
    r"|(?:ال)?معرف[ةه]\s+" + _AR_SRC_ADJ
    + r"|(?:استناد[اًا]*|بناء[ًا]*|اعتماد[اًا]*|وفق[اًا]*|حسب|باستخدام|من\s+خلال|كما\s+(?:ورد|وردت|جاء|جاءت|ذُكر|ذكر))"
    r"\s+(?:إلى\s+|على\s+|لل?|في\s+)?" + _AR_SRC_NOUN + r"\s+" + _AR_SRC_ADJ,
    re.IGNORECASE,
)


def _student_facing_errors(text):
    errors = []
    ids = sorted(set(_KB_ID.findall(text)))
    if ids:
        errors.append(
            "Text shows internal knowledge entry ids to the student (" + ", ".join(ids)
            + "); never mention entry ids, they belong only in context_used"
        )
    odd = sorted({
        ch for ch in text
        if ch.isalpha() and not _ALLOWED_LETTER.match(ch)
    })
    if odd:
        errors.append(
            "Text contains letters that are neither Arabic nor English (" + "".join(odd)
            + "); rewrite those words correctly"
        )
    broken = sorted({
        m.group(1) for m in _AR_GLUED_TO_LATIN.finditer(text)
        if m.group(1).replace("ـ", "") not in _AR_PREFIXES
    })
    if broken:
        errors.append(
            "Text glues Arabic letters to an English word (" + ", ".join(broken)
            + "); separate them or write the word fully in one language"
        )
    if _THIRD_PERSON.search(text):
        errors.append(
            "Text speaks about 'the student' in the third person; address the student "
            "directly as 'you'"
        )
    cited = _SOURCE_TALK.search(text)
    if cited:
        errors.append(
            "Text cites where the information came from ('" + cited.group(0) + "'); the "
            "student never sees the knowledge entries: explain the advice itself, in terms "
            "of the question or the student's data, without naming any source"
        )
    return errors


class ResponseValidator:
    def __init__(self, skill_vocabulary=None):
        # Plain strings are accepted for convenience (treated as normal skills).
        self.skills = [
            s if isinstance(s, Skill) else Skill(str(s)) for s in (skill_vocabulary or [])
        ]
        self._index = {}
        for s in self.skills:
            for n in (s.name, *s.aliases):
                self._index[n.strip().casefold()] = s.name.strip().casefold()
        # A name inside a longer name of ANOTHER skill ("React" in "React Native",
        # "CSS" in "Tailwind CSS") must not count as a mention of the shorter skill.
        named = [(n, s) for s in self.skills for n in (s.name, *s.aliases)]
        self._shadows = {}
        for n, s in named:
            longer = [
                m for m, t in named
                if t is not s and len(m) > len(n) and re.search(_word_pattern(n), m, re.IGNORECASE)
            ]
            if longer:
                self._shadows[n] = sorted(longer, key=len, reverse=True)

    def _key(self, name):
        n = str(name).strip().casefold()
        return self._index.get(n, n)

    def _mask(self, text, name):
        for longer in self._shadows.get(name, ()):
            text = re.sub(
                _word_pattern(longer), lambda m: " " * len(m.group(0)), text, flags=re.IGNORECASE
            )
        return text

    def _is_mentioned(self, text, skill):
        for name in (skill.name, *skill.aliases):
            text_for_name = self._mask(text, name)
            if skill.ambiguous:
                if _mentions_mid_sentence_exact(text_for_name, name):
                    return True
            elif _mentions_loosely(text_for_name, name):
                return True
        return False

    def _names_for(self, raw_name):
        """Every spelling (name + aliases) of the vocabulary skill `raw_name` maps to."""
        key = self._key(raw_name)
        names = {str(raw_name).strip()}
        for sk in self.skills:
            if self._key(sk.name) == key:
                names |= {sk.name, *sk.aliases}
        return [n for n in names if n]

    def _claims_has(self, text, raw_name):
        """True if `text` says the student already has/knows `raw_name`."""
        for name in self._names_for(raw_name):
            esc = re.escape(name)
            # Up to two words in between ("strong in backend Docker"), within the same
            # sentence: a word may contain dots ("Node.js") but not end with one, and no
            # line break is crossed ("strong in Docker.\nBecause SQL" is not about SQL).
            tail = (
                r"(?:[\w+#-]+(?:\.[\w+#-]+)*[ \t]+){0,2}"
                + r"(?<![\w+#])" + esc + r"(?![\w+#&])"
            )
            if re.search(_HAS_PREFIX + tail, text, re.IGNORECASE) or re.search(_HAS_AR.pattern + tail, text):
                return True
            bounded = r"(?<![\w+#])" + esc + r"(?![\w+#&])"
            if any(re.search(p.replace("{s}", bounded), text, re.IGNORECASE) for p in _HAS_AROUND):
                return True
        return False

    def find_skills(self, text):
        """Keys of the vocabulary skills named in `text` (knowledge entries, the question)."""
        text = _separate_scripts(str(text))
        return {self._key(s.name) for s in self.skills if self._is_mentioned(text, s)}

    def validate(
        self,
        raw,
        student: StudentData,
        extra_allowed=(),
        kb_ids=(),
        reply_language=None,
        data_available=True,
        allow_confirmation=False,
    ) -> ValidationResult:
        # ---- 1. Schema ----
        try:
            reply = LLMReply.model_validate(raw)
        except ValidationError as e:
            errors = [
                f"{'.'.join(str(p) for p in err['loc']) or 'reply'}: {err['msg']}"
                for err in e.errors()
            ]
            return ValidationResult(False, errors)

        errors = []

        # ---- 2. context_used ----
        allowed_context = {c.casefold() for c in kb_ids}
        if data_available:
            allowed_context |= set(STUDENT_CONTEXT_FIELDS)
        for item in reply.context_used:
            if item.casefold() not in allowed_context:
                errors.append(f"context_used names something that was not provided: {item}")

        # ---- 3. Confirmation ----
        if reply.requires_confirmation and not allow_confirmation:
            errors.append("requires_confirmation must be false: the Mentor only answers for now")

        text = "\n".join([reply.recommendation, reply.reason, *reply.next_actions])

        # ---- 4. Skills the student is said to have ----
        # "الـDocker" / "بـPython": split the scripts so the skill is seen (see docstring).
        skill_text = _separate_scripts(text)
        # Naming a skill is fine ("Front-end developers write HTML and JavaScript").
        # What must match the stored data is any claim that the student HAS it.
        # Only skills in student.skills (or COMPLETED roadmap steps) are skills the student
        # has. Reject "you already know X" for any other skill: a gap ("you already know
        # Docker"), a skill only named by a knowledge entry or by the student's question
        # ("you already know Kubernetes"), or an unfinished roadmap step.
        known = {self._key(s) for s in student.skills}
        known |= {self._key(st.skill) for st in student.roadmap if st.status == "COMPLETED"}
        gap_keys = {self._key(g) for g in student.gaps}
        candidates = {}
        for raw_name in (*student.gaps, *student.roadmap_skills, *extra_allowed):
            candidates.setdefault(self._key(raw_name), raw_name)
        for skill in self.skills:
            if self._is_mentioned(skill_text, skill):
                candidates.setdefault(self._key(skill.name), skill.name)
        for key, raw_name in candidates.items():
            if key in known or not self._claims_has(skill_text, raw_name):
                continue
            if key in gap_keys:
                errors.append(
                    f"Text says the student already has the skill {raw_name}, "
                    "but it is a gap in the stored data"
                )
            else:
                errors.append(
                    f"Text says the student already has the skill {raw_name}, "
                    "but the stored data does not list it among the student's skills"
                )

        # ---- 5. Statements of the score ----
        digits_text = _words_to_digits(text.translate(_ARABIC_DIGITS).replace("٪", "%"))
        stored = student.shown_score
        for claimed in dict.fromkeys(_claimed_scores(digits_text)):  # one error per number
            if stored is None or abs(claimed - stored) > 0.5:
                errors.append(
                    f"Text states a score of {claimed:g} but the stored score is "
                    f"{stored if stored is not None else 'not available (no analyzed CV yet)'}; "
                    "never state the score, the app shows it"
                )

        # ---- 6. Hiring claims ----
        def _is_promise(pattern, m):
            if _is_disclaimed(text, m.start()):
                return False
            # "isn't guaranteed to", "not guaranteed a job": a disclaimer, not a promise.
            if pattern is _GUARANTEED_TO and _negated_before(text, m.start(), window=25):
                return False
            return True

        for pattern in _HIRING:
            if any(_is_promise(pattern, m) for m in pattern.finditer(text)):
                errors.append("Text makes a hiring promise or probability claim; never do this")
                break
        else:
            for m in _GUARANTEE.finditer(text):
                if not _negated_before(text, m.start(), window=30):
                    errors.append("Text promises or guarantees a job outcome; never do this")
                    break

        # ---- 7. Ask-Before-Act ----
        if any(p.search(text) for p in _ACTED):
            errors.append("Text claims the roadmap or goals were changed; the Mentor only advises")

        # ---- 8. Language ----
        if reply_language:
            name = "Arabic" if reply_language == "ar" else "English"
            if not language_matches(reply.recommendation, reply_language):
                errors.append(f"The recommendation must be written in {name}")
            if reply.reason.strip() and not language_matches(reply.reason, reply_language):
                errors.append(f"The reason must be written in {name}")

        # ---- 9. Student-facing text ----
        errors += _student_facing_errors(text)

        if errors:
            return ValidationResult(False, errors)
        return ValidationResult(True, [], reply)