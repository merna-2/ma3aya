"""Reply-language rule .

The Mentor replies in the language of the student's most recent message.
Arabic-with-English-terms in -> Arabic out; English in -> English out.
Mixed or ambiguous messages default to the current UI language.
Thresholds are the share of Arabic words among all words that contain letters.

Franco-Arabic ("Arabizi", e.g. "ezay a3mel roadmap") is common among Egyptian students.
It is written in Latin letters, so it is counted as Arabic words when a word either
carries an Arabizi digit used as a letter, i.e. followed by a letter (a3mel, 3ayez,
7aga), or is one of a few unambiguous Arabizi words. Plain technical names are not
affected: only the digits 3, 5, 7, 9 count, a digit at the END of a word is a version
number (python3, html5, css3, web3, es5), and a small allow-list is excluded (w3c, 3d).

Only Arabic LETTERS count: Arabic punctuation and digits (U+060C comma, U+061F question
mark, Arabic-Indic digits) do not turn "What is SQL<U+061F>" into an Arabic word.
"""
import re

# At or above: Arabic. Half is enough: in a mixed Egyptian sentence the English words are
# almost always technical names ("إيه الفرق بين git add و git commit" is 4 Arabic / 4
# English words) while the Arabic words carry the sentence itself.
AR_THRESHOLD = 0.5
EN_THRESHOLD = 0.2  # at or below: English (a stray Arabic word is fine)
REPLY_MIN_AR_SHARE = 0.3  # a reply "in Arabic" needs at least this share

# Arabic letters only: no punctuation (U+060C, U+061B, U+061F), no digits, no tatweel.
_AR = re.compile(r"[ء-غف-يٱ-ۓۺ-ۼݐ-ݿ]")
_LAT = re.compile(r"[A-Za-z]")
# Arabizi digit used as a letter: 3 (ain) 5 (kha) 7 (ha) 9 (qaf), followed by a letter.
_ARABIZI_DIGIT = re.compile(r"(?i)[3579][a-z]")
_NOT_ARABIZI = {
    "w3c", "w3schools", "s3", "ec2", "h264", "x509", "p2p", "i18n", "l10n",
    "3d", "3ds", "5g", "7z",
}
_ARABIZI_WORDS = {
    "ezay", "ezzay", "azay", "ezai", "3ayez", "3ayz", "3ayza", "3awez",
    "a3mel", "3amel", "keda", "kda", "mesh", "msh", "3shan", "3ashan", "ashan", "momken",
    "enta", "enti", "lesa", "dlw2ty", "delwa2ty", "ana", "inta", "7aga", "ya3ni", "yaany",
    # function words that are never English: fe/fel/fil (fi / fi el), elly (illi), 3ala (ala)
    "fe", "fel", "fil", "elly", "ely", "3ala", "3la", "deh", "dah", "dih", "gedida", "gdida",
    "gedid", "ayh", "tamam", "ezayak", "ezayek", "3andy", "3ndy", "ba3d", "ba3den", "lazem",
}
_ARABIZI_STRONG = _ARABIZI_WORDS - {"ana"}  # "ana" alone is too ambiguous


def _is_arabizi(word):
    w = re.sub(r"[^\w]", "", word).lower()
    if not w or w in _NOT_ARABIZI:
        return False
    return w in _ARABIZI_STRONG or bool(_ARABIZI_DIGIT.search(w) and re.fullmatch(r"[a-z0-9]+", w))


def _counts(text):
    ar = lat = 0
    for word in text.split():
        if _AR.search(word) or (_LAT.search(word) and _is_arabizi(word)):
            ar += 1
        elif _LAT.search(word):
            lat += 1
    return ar, lat


def arabic_share(text):
    """Share of Arabic words among words with letters; None if there are none."""
    ar, lat = _counts(text)
    return ar / (ar + lat) if ar + lat else None


def detect_language(text, ui_language="en"):
    ui = ui_language if ui_language in ("ar", "en") else "en"
    share = arabic_share(text)
    if share is None:
        return ui
    if share >= AR_THRESHOLD:
        return "ar"
    if share <= EN_THRESHOLD:
        return "en"
    return ui


def language_matches(text, language):
    share = arabic_share(text)
    if share is None:
        return True
    if language == "ar":
        return share >= REPLY_MIN_AR_SHARE
    return share <= REPLY_MIN_AR_SHARE
