"""Asks the questions in questions.csv and saves answers + tools used.

python run_tests.py              all 25 questions -> agent_answers.csv
python run_tests.py Q21 Q08      only those ids   -> agent_answers_rerun.csv
QUESTIONS=held_out_questions.csv OUT=held_out_answers.csv python run_tests.py   (set in PowerShell with $env:)
"""
import csv
import os
import sys
import time

from agent import agent_session

ids = set(sys.argv[1:])
with open(os.environ.get("QUESTIONS", "questions.csv"), newline="", encoding="utf-8") as f:
    questions = [q for q in csv.DictReader(f) if not ids or q["id"] in ids]


def ask_with_retry(ask_agent, question):
    for wait in (20, 40, 60, 0):  # rate limit (429): wait and try again
        try:
            return ask_agent(question)
        except Exception as e:
            if "429" not in str(e) or not wait:
                raise
            print("  rate limit, waiting", wait, "s")
            time.sleep(wait)


out_name = os.environ.get("OUT") or ("agent_answers_rerun.csv" if ids else "agent_answers.csv")
with agent_session() as ask_agent, open(out_name, "w", newline="", encoding="utf-8") as out:
    w = csv.writer(out)
    w.writerow(["id", "question", "answer", "tools_used"])
    for q in questions:
        try:
            text, used = ask_with_retry(ask_agent, q["question"])
        except Exception as e:  # keep going; the error shows in the file
            text, used = f"ERROR: {e}", []
        w.writerow([q["id"], q["question"], text, " | ".join(used)])
        out.flush()
        print(q["id"], "done", "(" + ", ".join(u.split("(")[0] for u in used) + ")")
        time.sleep(3)  # stay under the 100K tokens-per-minute quota
