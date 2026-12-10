import sys
import time
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000"
TAG = sys.argv[1] if len(sys.argv) > 1 else "run"
NOT_FOUND = [
    "couldn't find", "could not find", "can't find", "cannot find", "don't have", "do not have",
    "no information", "unable to", "not able", "not mentioned", "no record", "not found",
    "doesn't exist", "does not exist", "no order",
]


def has_all(*w):
    return lambda a: all(x in a for x in w)


def has_any(*w):
    return lambda a: any(x in a for x in w)


# (id, category, session, question, answer_check, expected_tools, document_sources_expected)
SCENARIOS = [
    (1, "Document", "d1", "How many days do I have to return an item?", has_all("30"), [], True),
    (2, "Document", "d2", "How long does express delivery take?", has_any("1-2", "1 to 2", "one to two"), [], True),
    (3, "Document", "d3", "What are your support hours?", has_all("9", "6"), [], True),
    (4, "Unanswerable", "u1", "What is the CEO's favourite colour?", has_any(*NOT_FOUND), [], False),
    (5, "Unanswerable", "u2", "Who won the cricket world cup in 2011?", has_any(*NOT_FOUND), [], False),
    (6, "CRM", "c1", "What is Rahul Sharma's email and plan?", has_all("rahul@example.com", "gold"), ["get_customer"], False),
    (7, "CRM", "c2", "Which city does Priya Nair live in?", has_all("kochi"), ["get_customer"], False),
    (8, "Order", "o1", "What is the status of order 1001?", has_all("shipped"), ["get_order_status"], False),
    (9, "Order", "o2", "Where is order 9999?", has_any(*NOT_FOUND), ["get_order_status"], False),
]

rows = []


def add_row(i, cat, q, ok, dt, tools, src, notes):
    rows.append({"id": i, "cat": cat, "q": q[:45], "ok": ok, "dt": dt, "tools": ", ".join(tools) or "-", "src": src, "notes": notes})
    print(f"[{i:>2}] {'PASS' if ok else 'FAIL'} {dt:5.1f}s tools={tools or '-'} {notes if not ok else ''}")


# upload the test document
try:
    with open(Path(__file__).parent / "sample_docs" / "policy.txt", "rb") as f:
        up = requests.post(f"{BASE}/documents", files={"file": ("policy.txt", f)}, timeout=30)
    print("Upload:", up.status_code, up.json())
except requests.ConnectionError:
    sys.exit("Server not running. Start it first: uvicorn main:app --reload")

for i, cat, sess, q, check, exp_tools, exp_src in SCENARIOS:
    t = time.time()
    try:
        r = requests.post(f"{BASE}/chat", json={"session_id": sess, "message": q}, timeout=90)
    except requests.RequestException as e:
        add_row(i, cat, q, False, time.time() - t, [], "-", f"request failed: {e}")
        continue
    dt = time.time() - t
    if not r.ok:
        add_row(i, cat, q, False, dt, [], "-", f"HTTP {r.status_code}")
        continue
    d = r.json()
    ans, tools, nsrc = d["answer"].lower(), d.get("tools_used", []), len(d["sources"])
    problems = []
    if not check(ans):
        problems.append("answer check failed")
    if sorted(set(tools)) != sorted(exp_tools):
        problems.append(f"tools {sorted(set(tools))} != {exp_tools}")
    if (nsrc > 0) != exp_src:
        problems.append(f"sources shown={nsrc}, expected {'some' if exp_src else 'none'}")
    add_row(i, cat, q, not problems, dt, tools, nsrc, "; ".join(problems) or "OK")
    print("      answer:", d["answer"][:120].replace("\n", " "))

# 10: email draft (uses the order conversation from scenario 8)
t = time.time()
r = requests.post(f"{BASE}/draft-email", json={"session_id": "o1", "tone": "friendly"}, timeout=90)
dt = time.time() - t
if r.ok:
    d = r.json()
    good = bool(d["subject"].strip()) and "1001" in d["body"] and d["body"].lower().startswith(("hi", "dear", "hello"))
    add_row(10, "Email draft", "Draft email for order 1001 chat", good, dt, ["draft-email"], "-", "OK" if good else "subject/body check failed")
    print("      subject:", d["subject"])
else:
    add_row(10, "Email draft", "Draft email for order 1001 chat", False, dt, ["draft-email"], "-", f"HTTP {r.status_code}")

# results table
lines = [
    "| # | Category | Question | Result | Time (s) | Tools used | Doc sources | Notes |",
    "|---|---|---|---|---|---|---|---|",
]
for r_ in rows:
    lines.append(f"| {r_['id']} | {r_['cat']} | {r_['q']} | {'PASS' if r_['ok'] else 'FAIL'} | {r_['dt']:.1f} | {r_['tools']} | {r_['src']} | {r_['notes']} |")
passed = sum(r_["ok"] for r_ in rows)
avg = sum(r_["dt"] for r_ in rows) / len(rows)
lines.append(f"\n**Passed {passed}/{len(rows)} | average response time {avg:.1f}s**")
out = "\n".join(lines)
print("\n" + out)
Path(__file__).parent.joinpath(f"results_{TAG}.md").write_text(out, encoding="utf-8")
print(f"\nSaved results_{TAG}.md")