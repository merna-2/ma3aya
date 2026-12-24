"""Error codes returned by the CV document-processing step.

Every failure raises CVProcessingError with a stable `code`. The backend maps it to the
standard envelope from the master spec (§9): {success: false, error: {code, message, details}}.
The HTTP status in HTTP_STATUS is a proposal and still needs agreement from the backend team (Mayada & Nour).
"""

from __future__ import annotations

UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
FILE_EMPTY = "FILE_EMPTY"
FILE_TOO_LARGE = "FILE_TOO_LARGE"
FILE_CORRUPTED = "FILE_CORRUPTED"
FILE_PASSWORD_PROTECTED = "FILE_PASSWORD_PROTECTED"
NO_TEXT_FOUND = "NO_TEXT_FOUND"
CV_NOT_ENGLISH = "CV_NOT_ENGLISH"

MESSAGES = {
    UNSUPPORTED_FILE_TYPE: "This file type isn't supported. Please upload your CV as a PDF, DOCX, PNG or JPG.",
    FILE_EMPTY: "The uploaded file is empty. Please choose your CV file again.",
    FILE_TOO_LARGE: "This file is too large. Please upload a smaller version of your CV.",
    FILE_CORRUPTED: "We couldn't open this file. It may be damaged. Please export your CV again and re-upload it.",
    FILE_PASSWORD_PROTECTED: "This file is password-protected. Please remove the password and upload it again.",
    NO_TEXT_FOUND: "We couldn't read any text in this file. Please upload a text-based PDF or a DOCX file.",
    CV_NOT_ENGLISH: "Ma3aya currently analyzes CVs written in English. Please upload an English version of your CV.",
}

# More specific messages for common cases (P1, Merna 2026-12-15: PDF/DOCX only, tell the student to export).
# Approved by Merna (N9, 2026-12-22) for every unsupported type, images included. The UI still shows
# its own approved text by code + details (D11); the Arabic is in docs/cv_analyzer/output_schema.md.
MESSAGE_IMAGE_FILE = MESSAGES[UNSUPPORTED_FILE_TYPE]
MESSAGE_SCANNED_PDF = ("This PDF looks like a scanned image, so we can't read its text. "
                       "Please export your CV as a text-based PDF from Word or Google Docs and upload it again.")
# Proposal for the API contract (Nada, 2026-12-16): which errors come back at upload time as an HTTP
# error (design B-05) and which only show up later as a FAILED job (design B-06).
UPLOAD_TIME_ERRORS = (UNSUPPORTED_FILE_TYPE, FILE_EMPTY, FILE_TOO_LARGE)
JOB_TIME_ERRORS = (FILE_CORRUPTED, FILE_PASSWORD_PROTECTED, NO_TEXT_FOUND, CV_NOT_ENGLISH)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".gif", ".bmp", ".tif", ".tiff")

# Proposal only — to be agreed with the backend team (Mayada & Nour).
HTTP_STATUS = {
    UNSUPPORTED_FILE_TYPE: 415,
    FILE_EMPTY: 422,
    FILE_TOO_LARGE: 413,
    FILE_CORRUPTED: 422,
    FILE_PASSWORD_PROTECTED: 422,
    NO_TEXT_FOUND: 422,
    CV_NOT_ENGLISH: 422,
}


class CVProcessingError(Exception):
    def __init__(self, code: str, details: dict | None = None, message: str | None = None):
        self.code = code
        self.message = message or MESSAGES[code]
        self.details = details or {}
        super().__init__(f"{code}: {self.message}")

    @property
    def http_status(self) -> int:
        return HTTP_STATUS[self.code]

    def to_envelope(self) -> dict:
        return {
            "success": False,
            "error": {"code": self.code, "message": self.message, "details": self.details},
        }
