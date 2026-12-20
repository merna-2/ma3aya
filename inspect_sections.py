from pathlib import Path

files = {
    "CURRENT": Path("docs/readiness/readiness_spec.md"),
    "BACKUP": Path("docs/readiness/readiness_spec.before_consistency_cleanup.bak"),
}

ranges = [(630, 665), (825, 850)]

for label, path in files.items():
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    print(f"\n========== {label} ==========")

    for start, end in ranges:
        print(f"\n--- Lines {start}-{end} ---")
        for n in range(start, min(end, len(lines)) + 1):
            print(f"{n}: {lines[n-1].encode('unicode_escape').decode('ascii')}")
