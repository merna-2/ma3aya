from pathlib import Path

p = Path("docs/readiness/readiness_spec.md")
lines = p.read_text(encoding="utf-8").splitlines()

for n in [635, 637, 639, 653, 656, 660, 831, 846]:
    line = lines[n - 1]
    arabic = sum("\u0600" <= ch <= "\u06ff" for ch in line)
    suspicious = "???" in line or "????" in line

    print(f"\nLINE {n}:")
    print(line.encode("unicode_escape").decode("ascii"))
    print(f"Arabic characters: {arabic} | Suspicious question marks: {suspicious}")

print("\nUTF-8 decode: PASS")
