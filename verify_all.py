"""
Automated API-level verification script for KTU Assistant.
Tests all 8 scenarios without needing a browser.
Run from the project directory with the Flask server already running on port 5000.
"""
import requests
import json
import os
import sys
import time

BASE = "http://localhost:5000"
TEST_DIR = "test_data"
TEXTBOOK = os.path.join(TEST_DIR, "test_textbook.pdf")
QPAPER   = os.path.join(TEST_DIR, "test_qpaper.pdf")
ANSWERSH = os.path.join(TEST_DIR, "test_answersheet.pdf")

results = []

def log(test_id, status, detail):
    icon = "✅ PASS" if status else "❌ FAIL"
    line = f"{icon}  [{test_id}]  {detail}"
    print(line)
    results.append({"id": test_id, "pass": status, "detail": detail})

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

# ─────────────────────────────────────────────────────────────────────────────
# Helper: create a requests.Session (simulates a browser session with cookies)
# ─────────────────────────────────────────────────────────────────────────────
def new_session():
    s = requests.Session()
    # Touch the index to initialise Flask session cookie
    r = s.get(BASE, timeout=10)
    assert r.status_code == 200, f"App not reachable: {r.status_code}"
    return s


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 1 — Upload Notes (Session 1)")
# ─────────────────────────────────────────────────────────────────────────────
sess1 = new_session()

with open(TEXTBOOK, "rb") as f:
    resp = sess1.post(f"{BASE}/upload", files={"files": ("test_textbook.pdf", f, "application/pdf")}, timeout=60)

data = resp.json()
ok = resp.status_code == 200 and "Successfully processed" in data.get("response", "")
log("TEST-1  Upload Notes", ok, data.get("response", "No response"))


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 2 — Notes-Grounded Chat Answers")
# ─────────────────────────────────────────────────────────────────────────────
time.sleep(1)

q2a = "What are the three elements of the fire triangle?"
resp = sess1.post(f"{BASE}/chat", json={"message": q2a}, timeout=120)
ans = resp.json().get("response", "")
print(f"\nQ: {q2a}\nA: {ans[:300]}")
# Check keywords from the notes
in_notes = any(w in ans.lower() for w in ["fuel", "heat", "oxygen", "fire triangle"])
not_fallback = "not available in the uploaded notes" not in ans.lower()
log("TEST-2a Fire Triangle (in-notes)", in_notes and not_fallback, ans[:200])

q2b = "What does PPE stand for and why is it considered the last line of defence?"
resp = sess1.post(f"{BASE}/chat", json={"message": q2b}, timeout=120)
ans = resp.json().get("response", "")
print(f"\nQ: {q2b}\nA: {ans[:300]}")
in_notes = any(w in ans.lower() for w in ["personal protective equipment", "ppe", "last line"])
not_fallback = "not available in the uploaded notes" not in ans.lower()
log("TEST-2b PPE Definition (in-notes)", in_notes and not_fallback, ans[:200])

q2c = "Explain the PASS technique for fire extinguisher operation."
resp = sess1.post(f"{BASE}/chat", json={"message": q2c}, timeout=120)
ans = resp.json().get("response", "")
print(f"\nQ: {q2c}\nA: {ans[:300]}")
in_notes = any(w in ans.lower() for w in ["pull", "aim", "squeeze", "sweep", "pass"])
not_fallback = "not available in the uploaded notes" not in ans.lower()
log("TEST-2c PASS Technique (in-notes)", in_notes and not_fallback, ans[:200])


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 3 — Out-of-Notes Fallback")
# ─────────────────────────────────────────────────────────────────────────────
FALLBACK = "this information is not available in the uploaded notes"

q3a = "What is the working principle of a nuclear reactor and its safety systems?"
resp = sess1.post(f"{BASE}/chat", json={"message": q3a}, timeout=120)
ans = resp.json().get("response", "")
print(f"\nQ: {q3a}\nA: {ans[:300]}")
is_fallback = FALLBACK in ans.lower()
log("TEST-3a Nuclear Reactor (fallback)", is_fallback, f"Response: '{ans[:150]}'")

q3b = "What are the main provisions of the Indian Contract Act 1872?"
resp = sess1.post(f"{BASE}/chat", json={"message": q3b}, timeout=120)
ans = resp.json().get("response", "")
print(f"\nQ: {q3b}\nA: {ans[:300]}")
is_fallback = FALLBACK in ans.lower()
log("TEST-3b Contract Act (fallback)", is_fallback, f"Response: '{ans[:150]}'")


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 4 — Generate Answer Key (Mixed Questions)")
# ─────────────────────────────────────────────────────────────────────────────
with open(QPAPER, "rb") as f:
    resp = sess1.post(f"{BASE}/generate_key",
                      files={"file": ("test_qpaper.pdf", f, "application/pdf")},
                      timeout=300)

data = resp.json()
answer_key_text = data.get("response", "")
print(f"\nAnswer Key (first 600 chars):\n{answer_key_text[:600]}")

# Check Q1-Q7 have substantive answers
has_covered_answers = any(w in answer_key_text.lower() for w in ["fuel", "heat", "oxygen", "ppe", "pass", "heinrich"])
# Check Q8-Q10 have the fallback
has_fallback_for_uncovered = FALLBACK in answer_key_text.lower()
ok = resp.status_code == 200 and has_covered_answers
log("TEST-4  Answer Key - Covered Qs answered", ok, f"Has note content: {has_covered_answers}, Has fallback for out-of-scope: {has_fallback_for_uncovered}")
log("TEST-4b Answer Key - Fallback for out-of-scope", has_fallback_for_uncovered, f"Fallback phrase present: {has_fallback_for_uncovered}")


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 5 — PDF Export (Answer Key)")
# ─────────────────────────────────────────────────────────────────────────────
payload = {"content": answer_key_text, "filename": "Answer_Key.pdf"}
resp = sess1.post(f"{BASE}/download_pdf", json=payload, timeout=30)
is_pdf = resp.status_code == 200 and resp.headers.get("Content-Type", "") == "application/pdf"
cd = resp.headers.get("Content-Disposition", "")
correct_name = "Answer_Key.pdf" in cd
log("TEST-5  PDF Export (Answer Key)", is_pdf and correct_name, f"Status:{resp.status_code}, Content-Type:{resp.headers.get('Content-Type')}, Disposition:{cd}")


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 6 — Evaluate Answer Sheet")
# ─────────────────────────────────────────────────────────────────────────────
with open(ANSWERSH, "rb") as f:
    resp = sess1.post(f"{BASE}/evaluate_sheet",
                      files={"file": ("test_answersheet.pdf", f, "application/pdf")},
                      data={"answer_key": answer_key_text, "strictness": "Medium"},
                      timeout=300)

data = resp.json()
eval_text = data.get("response", "")
print(f"\nEvaluation Report (first 800 chars):\n{eval_text[:800]}")

# Check required format fields
has_marks_awarded   = "marks awarded" in eval_text.lower()
has_correct_answer  = "correct answer" in eval_text.lower()
has_student_answer  = "student answer" in eval_text.lower()
has_missing_points  = "missing points" in eval_text.lower()
has_suggestions     = "suggestions" in eval_text.lower()
has_total_score     = "total score" in eval_text.lower()
all_format_ok = all([has_marks_awarded, has_correct_answer, has_student_answer, has_missing_points, has_suggestions])
log("TEST-6  Eval - Marks Awarded section",  has_marks_awarded,  f"Found: {has_marks_awarded}")
log("TEST-6  Eval - Correct Answer section", has_correct_answer, f"Found: {has_correct_answer}")
log("TEST-6  Eval - Student Answer section", has_student_answer, f"Found: {has_student_answer}")
log("TEST-6  Eval - Missing Points section", has_missing_points, f"Found: {has_missing_points}")
log("TEST-6  Eval - Suggestions section",    has_suggestions,    f"Found: {has_suggestions}")
log("TEST-6  Eval - Total Score present",    has_total_score,    f"Found: {has_total_score}")

# PDF export of evaluation
resp2 = sess1.post(f"{BASE}/download_pdf", json={"content": eval_text, "filename": "Evaluation_Report.pdf"}, timeout=30)
is_pdf2 = resp2.status_code == 200 and "application/pdf" in resp2.headers.get("Content-Type", "")
cd2 = resp2.headers.get("Content-Disposition", "")
correct_name2 = "Evaluation_Report.pdf" in cd2
log("TEST-6b Eval PDF Export", is_pdf2 and correct_name2, f"Status:{resp2.status_code}, Disposition:{cd2}")


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 7 — Clear Knowledge Base")
# ─────────────────────────────────────────────────────────────────────────────
resp = sess1.post(f"{BASE}/clear_db", timeout=30)
data = resp.json()
cleared = resp.status_code == 200 and "cleared" in data.get("response", "").lower()
log("TEST-7a Clear DB - Success message", cleared, data.get("response", ""))

# Ask after clearing — should get "please upload notes first"
resp = sess1.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
data = resp.json()
ans = data.get("response", "")
print(f"\nPost-clear response: {ans}")
refused = resp.status_code == 400 or "upload" in ans.lower() or "please upload" in ans.lower()
log("TEST-7b Post-Clear Query Refused", refused, f"Response: '{ans[:150]}'")


# ─────────────────────────────────────────────────────────────────────────────
section("TEST 8 — Session Isolation")
# ─────────────────────────────────────────────────────────────────────────────
# Session 2: brand new session, no upload
sess2 = new_session()
resp = sess2.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
data = resp.json()
ans = data.get("response", "")
print(f"\nSession 2 (no upload) response: {ans}")
sess2_refused = resp.status_code == 400 or "upload" in ans.lower() or "please upload" in ans.lower()
log("TEST-8a Session 2 (no DB) Refused", sess2_refused, f"Response: '{ans[:150]}'")

# Upload notes in Session 2
with open(TEXTBOOK, "rb") as f:
    resp = sess2.post(f"{BASE}/upload", files={"files": ("test_textbook.pdf", f, "application/pdf")}, timeout=60)
data = resp.json()
ok_upload2 = resp.status_code == 200 and "processed" in data.get("response", "").lower()
log("TEST-8b Session 2 Upload", ok_upload2, data.get("response", ""))

# Session 2 should now answer
resp = sess2.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=120)
ans = resp.json().get("response", "")
sess2_answers = any(w in ans.lower() for w in ["fuel", "heat", "oxygen"])
log("TEST-8c Session 2 Answers from Notes", sess2_answers, f"Response: '{ans[:150]}'")

# Session 1 (cleared) should still refuse
resp = sess1.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
data = resp.json()
ans1 = data.get("response", "")
sess1_still_refused = resp.status_code == 400 or "upload" in ans1.lower() or "please upload" in ans1.lower()
log("TEST-8d Session 1 (cleared) still refuses", sess1_still_refused, f"Response: '{ans1[:150]}'")


# ─────────────────────────────────────────────────────────────────────────────
section("FINAL SUMMARY")
# ─────────────────────────────────────────────────────────────────────────────
passed = sum(1 for r in results if r["pass"])
total  = len(results)
hallucination_tests = [r for r in results if "3a" in r["id"] or "3b" in r["id"]]
hallucination_detected = not all(r["pass"] for r in hallucination_tests)

print(f"\n{'='*60}")
print(f"  RESULTS: {passed}/{total} tests passed")
print(f"  HALLUCINATION DETECTED: {'YES ❌' if hallucination_detected else 'NO ✅'}")
print(f"{'='*60}\n")

for r in results:
    icon = "✅" if r["pass"] else "❌"
    print(f"  {icon}  {r['id']}: {r['detail'][:100]}")

print(f"\n{'='*60}")
if passed == total:
    print("  🎉  ALL TESTS PASSED — System is PRODUCTION READY")
elif passed >= total * 0.8:
    print(f"  ⚠️   {total - passed} test(s) failed — Minor issues to address")
else:
    print(f"  🚨  {total - passed} test(s) failed — Significant issues found")
print(f"{'='*60}\n")
