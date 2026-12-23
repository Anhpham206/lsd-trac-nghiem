import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
data = json.load(open("lsd-quiz-web/data/questions.json", encoding="utf-8"))
print("Total:", len(data["questions"]))

print("\n--- Questions with != 4 options ---")
for q in data["questions"]:
    if len(q["options"]) != 4:
        print(f"#{q['id']} Ch{q['chapter']} ({len(q['options'])} opts) ans={q['correctIndex']}: {q['question'][:90]}")
        for i, o in enumerate(q["options"]):
            print(f"   {'ABCD'[i]}. {o[:80]}")

print("\n--- Questions containing inline 'A.' or 'B.' ---")
for q in data["questions"]:
    if re.search(r"\b[A-D]\.\s", q["question"]):
        print(f"#{q['id']} Ch{q['chapter']}: {q['question']}")

print("\n--- Options containing 'A.'/'B.'/'C.'/'D.' ---")
for q in data["questions"]:
    for i, o in enumerate(q["options"]):
        if re.search(r"\s+[B-D]\.\s", o):
            print(f"#{q['id']} Ch{q['chapter']} opt {'ABCD'[i]}: {o}")
        if "chắc chắn" in o.lower() or "nghĩa là" in o.lower() and len(o) > 200:
            print(f"#{q['id']} Ch{q['chapter']} note? opt {'ABCD'[i]}: {o}")

print("\n--- Check duplicate-like or empty options ---")
for q in data["questions"]:
    if not q["question"] or any(not o for o in q["options"]):
        print(f"EMPTY #{q['id']}: {q}")
    if len(q["options"]) > 4:
        print(f">4 OPTS #{q['id']}: {q}")
