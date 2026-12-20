from pathlib import Path

lines = Path("docs/readiness/readiness_spec.md").read_text(encoding="utf-8").splitlines()

terms = ["### 6.5", "C22", "C21 (", "C20 (", "Generated:", "ma3aya_feasible"]

for term in terms:
    matches = [i for i, line in enumerate(lines) if term in line]
    print(f"\n========== {term} ==========")
    if not matches:
        print("NOT FOUND")
        continue
    for i in matches:
        start = max(0, i - 2)
        end = min(len(lines), i + 4)
        for j in range(start, end):
            print(f"{j+1}: {lines[j].encode('unicode_escape').decode('ascii')}")
