from pathlib import Path

p = Path("docs/readiness/readiness_spec.md")
lines = p.read_text(encoding="utf-8").splitlines()

terms = [
    "### 6.3",
    "SUP-2",
    "SUP-3",
    "| B7 |",
    "Offline RF experiment",
]

for term in terms:
    matches = [i for i, line in enumerate(lines) if term in line]
    print(f"\n========== {term} ==========")

    if not matches:
        print("NOT FOUND")
        continue

    for i in matches:
        start = max(0, i - 1)
        end = min(len(lines), i + 2)

        for j in range(start, end):
            line = lines[j]
            print(f"{j+1}: {line.encode('unicode_escape').decode('ascii')}")
