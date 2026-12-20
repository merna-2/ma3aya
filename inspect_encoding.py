from pathlib import Path

files = [
    Path("docs/readiness/readiness_spec.md"),
    Path("docs/readiness/readiness_spec.before_consistency_cleanup.bak"),
]

for p in files:
    print("\n==========", p.name, "==========")
    lines = p.read_text(encoding="utf-8-sig").splitlines()

    for i, line in enumerate(lines, 1):
        if any(key in line for key in [
            "6.3", "6.4", "B7", "Offline RF experiment",
            "Implementation step 8"
        ]):
            print(f"{i}: {line.encode('unicode_escape').decode('ascii')}")
