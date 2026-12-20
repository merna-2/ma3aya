from pathlib import Path
import shutil

p = Path("docs/readiness/readiness_spec.md")
backup = Path("docs/readiness/readiness_spec.before_trackid_repair.bak")

text = p.read_text(encoding="utf-8")

replacements = {
    "| **JSON keys** | `snake_case`. ??? ??? query param ??? `trackId` ??? ??? Plan? ??? ?????? ?? Mayada ?? D-C11. |":
    "| **JSON keys** | `snake_case` for JSON keys; the query parameter is `trackId` (D-C11). |",

    "| **Track identifier** | `career_code` string? ?? `backend`. ????? ?? D-C11 ?? `trackId` ?? ??? API ??????? ??? ??? `career_code` string. |":
    "| **Track identifier** | `career_code` is a string (e.g. `backend`); the API exposes it through the `trackId` query parameter (D-C11). |",

    "| 8 | `track_id`: `career_code` string ??? int ± ?`trackId` ??? `track_id` | ± ????? ?? D-C11: `career_code` string ???? query param ???? `trackId` |":
    "| 8 | `track_id` maps to the string `career_code` (not an integer); the API query parameter is `trackId`. | Confirmed in D-C11: `career_code` is a string and `trackId` is the query parameter. |",
}

for old, new in replacements.items():
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"STOP: expected exactly 1 match, found {count}: {old[:70]}")

shutil.copy2(p, backup)

for old, new in replacements.items():
    text = text.replace(old, new, 1)

p.write_text(text, encoding="utf-8", newline="\n")

check = p.read_text(encoding="utf-8")
print("Track identifier repairs: PASS")
print("UTF-8 read-back:", "PASS" if check else "FAIL")
print("Backup:", backup)

for i, line in enumerate(check.splitlines(), 1):
    if i in (46, 47, 754):
        print(f"{i}: {line}")
