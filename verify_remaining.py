"""
Targeted verification: Tests 4, 6, 7, 8
(Tests 1-3 and 5 already passed in previous run)
"""
import requests
import re
import os
import sys
import time

BASE = "http://localhost:5000"
TEST_DIR = "test_data"
TEXTBOOK = os.path.join(TEST_DIR, "test_textbook.pdf")
QPAPER   = os.path.join(TEST_DIR, "test_qpaper.pdf")
ANSWERSH = os.path.join(TEST_DIR, "test_answersheet.pdf")

FALLBACK = "this information is not available in the uploaded notes"

results = []

def log(test_id, status, detail):
    icon = "PASS" if status else "FAIL"
    print(f"[{icon}] {test_id}: {detail}")
    results.append({"id": test_id, "pass": status, "detail": detail})

def section(title):
    print(f"\n{'='*60}\n  {title}\n{'='*60}")

def new_session():
    s = requests.Session()
    r = s.get(BASE, timeout=10)
    assert r.status_code == 200
    return s

def upload_notes(sess):
    with open(TEXTBOOK, "rb") as f:
        r = sess.post(f"{BASE}/upload",
                      files={"files": ("test_textbook.pdf", f, "application/pdf")},
                      timeout=60)
    return r


# ============================================================
# TEST 4 — Generate Answer Key (with new extraction logic)
# ============================================================
section("TEST 4 -- Generate Answer Key (Fixed Extraction)")

sess1 = new_session()
r = upload_notes(sess1)
ok = r.status_code == 200 and "processed" in r.json().get("response", "").lower()
log("TEST-4-SETUP Upload", ok, r.json().get("response", ""))

answer_key_text = ""
if ok:
    with open(QPAPER, "rb") as f:
        r = sess1.post(f"{BASE}/generate_key",
                       files={"file": ("test_qpaper.pdf", f, "application/pdf")},
                       timeout=300)
    data = r.json()
    answer_key_text = data.get("response", "")
    print(f"\nAnswer Key preview (first 800 chars):\n{answer_key_text[:800]}\n")

    has_covered = any(w in answer_key_text.lower() for w in ["fuel", "heat", "oxygen", "ppe", "pass", "heinrich", "fire triangle", "extinguisher"])
    has_fallback = FALLBACK in answer_key_text.lower()
    generated_ok = r.status_code == 200 and has_covered

    log("TEST-4a Answer Key generated OK",             generated_ok, f"Status:{r.status_code}, has_note_content:{has_covered}")
    log("TEST-4b Fallback for out-of-scope Qs",       has_fallback,  f"Fallback phrase in answer key: {has_fallback}")


# ============================================================
# TEST 6 — Evaluate Answer Sheet
# ============================================================
section("TEST 6 -- Evaluate Answer Sheet")

if not answer_key_text:
    answer_key_text = "Q1: Fire triangle = fuel, heat, oxygen [3 Marks]\nQ2: PPE = Personal Protective Equipment [3 Marks]"

with open(ANSWERSH, "rb") as f:
    r = sess1.post(f"{BASE}/evaluate_sheet",
                   files={"file": ("test_answersheet.pdf", f, "application/pdf")},
                   data={"answer_key": answer_key_text, "strictness": "Medium"},
                   timeout=300)

data = r.json()
eval_text = data.get("response", "")
print(f"\nEvaluation Report preview (first 1000 chars):\n{eval_text[:1000]}\n")

has_marks    = "marks awarded" in eval_text.lower()
has_correct  = "correct answer" in eval_text.lower()
has_student  = "student answer" in eval_text.lower()
has_missing  = "missing points" in eval_text.lower()
has_suggest  = "suggestions" in eval_text.lower()
has_total    = "total score" in eval_text.lower()

log("TEST-6a Marks Awarded section",   has_marks,   f"Found: {has_marks}")
log("TEST-6b Correct Answer section",  has_correct, f"Found: {has_correct}")
log("TEST-6c Student Answer section",  has_student, f"Found: {has_student}")
log("TEST-6d Missing Points section",  has_missing, f"Found: {has_missing}")
log("TEST-6e Suggestions section",     has_suggest, f"Found: {has_suggest}")
log("TEST-6f Total Score present",     has_total,   f"Found: {has_total}")

# Eval PDF export
r2 = sess1.post(f"{BASE}/download_pdf",
                json={"content": eval_text, "filename": "Evaluation_Report.pdf"},
                timeout=30)
is_pdf  = r2.status_code == 200 and "application/pdf" in r2.headers.get("Content-Type", "")
cd      = r2.headers.get("Content-Disposition", "")
correct = "Evaluation_Report.pdf" in cd
log("TEST-6g Evaluation PDF export", is_pdf and correct, f"Status:{r2.status_code}, Disposition:{cd}")


# ============================================================
# TEST 7 — Clear Knowledge Base
# ============================================================
section("TEST 7 -- Clear Knowledge Base")

r = sess1.post(f"{BASE}/clear_db", timeout=30)
data = r.json()
cleared = r.status_code == 200 and "cleared" in data.get("response", "").lower()
log("TEST-7a Clear DB success", cleared, data.get("response", ""))

time.sleep(1)

# After clear, ask a question — must refuse (400) or say upload first
r = sess1.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
ans = r.json().get("response", "")
refused = r.status_code == 400 or "upload" in ans.lower()
log("TEST-7b Post-clear query refused", refused, f"Status:{r.status_code}, Response:'{ans[:120]}'")


# ============================================================
# TEST 8 — Session Isolation
# ============================================================
section("TEST 8 -- Session Isolation")

# New browser session (no notes uploaded)
sess2 = new_session()
r = sess2.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
ans = r.json().get("response", "")
refused2 = r.status_code == 400 or "upload" in ans.lower()
log("TEST-8a Session-2 (no DB) refused", refused2, f"Status:{r.status_code}, Response:'{ans[:120]}'")

# Upload notes in Session 2
r = upload_notes(sess2)
ok2 = r.status_code == 200 and "processed" in r.json().get("response","").lower()
log("TEST-8b Session-2 upload success", ok2, r.json().get("response",""))

# Session 2 should now answer correctly
r = sess2.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=120)
ans2 = r.json().get("response", "")
s2_answers = any(w in ans2.lower() for w in ["fuel", "heat", "oxygen"])
log("TEST-8c Session-2 answers from notes", s2_answers, f"Response:'{ans2[:120]}'")

# Session 1 (cleared) should still refuse
r = sess1.post(f"{BASE}/chat", json={"message": "What is the fire triangle?"}, timeout=30)
ans1 = r.json().get("response", "")
s1_still_refused = r.status_code == 400 or "upload" in ans1.lower()
log("TEST-8d Session-1 (cleared) still refuses", s1_still_refused, f"Status:{r.status_code}, Response:'{ans1[:120]}'")


# ============================================================
# SUMMARY
# ============================================================
section("FINAL SUMMARY")
passed = sum(1 for r in results if r["pass"])
total  = len(results)
print(f"\nRESULTS: {passed}/{total} targeted tests passed\n")
for r in results:
    icon = "PASS" if r["pass"] else "FAIL"
    print(f"  [{icon}] {r['id']}: {r['detail'][:90]}")
print()
