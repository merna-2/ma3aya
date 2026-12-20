from pathlib import Path
import shutil

path = Path("docs/readiness/readiness_spec.md")
backup = Path("docs/readiness/readiness_spec.before_metric_symbols.bak")

text = path.read_text(encoding="utf-8")
shutil.copy2(path, backup)

replacements = {
    " ? ": " ± ",
    "3.97?": "3.97×",
    "4.67?": "4.67×",
    "1.41?": "1.41×",
    "1.38?": "1.38×",
    "2.46?": "2.46×",
    "2.23?": "2.23×",
    "0.230?0.233": "0.230-0.233",
    "0.226?0.237": "0.226-0.237",
}

for old, new in replacements.items():
    count = text.count(old)
    if count == 0:
        raise SystemExit(f"STOP: pattern not found: {old!r}")
    text = text.replace(old, new)
    print(f"Replaced {count}: {old} -> {new}")

path.write_text(text, encoding="utf-8", newline="\n")

check = path.read_text(encoding="utf-8")
print("\nVerification:")
print("Remaining suspicious metric patterns:",
      any(x in check for x in ["0.659 ? 0.012", "3.97?", "0.230?0.233"]))
print("UTF-8 read-back: PASS")
print("Backup:", backup)
