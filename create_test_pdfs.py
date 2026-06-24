"""
Generate test PDFs for KTU Assistant verification testing.
Creates:
  test_data/test_textbook.pdf   - Notes on Fire Safety & PPE (Topic A)
  test_data/test_qpaper.pdf     - Questions: some covered by notes, some not
  test_data/test_answersheet.py - Student answer sheet PDF
"""
import os
from fpdf import FPDF

os.makedirs("test_data", exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# 1. TEST TEXTBOOK  (Topic A: Fire Safety & PPE)
# ─────────────────────────────────────────────────────────────────────────────
tb = FPDF()
tb.add_page()
tb.set_margins(15, 15, 15)

def heading(pdf, text, size=16):
    pdf.set_font("Arial", "B", size)
    pdf.multi_cell(0, 10, text)
    pdf.ln(2)

def body(pdf, text, size=11):
    pdf.set_font("Arial", "", size)
    pdf.multi_cell(0, 7, text)
    pdf.ln(3)

heading(tb, "Industrial Safety Engineering - Study Notes")
heading(tb, "Chapter 1: Fire Safety", 14)

body(tb, """Fire is a chemical reaction involving rapid oxidation of a material. Three elements are required for fire to occur: fuel, heat, and oxygen. This is known as the Fire Triangle. Removing any one element extinguishes the fire.""")

body(tb, """Classes of Fire:
- Class A: Ordinary combustibles (wood, paper, cloth). Use water or foam extinguisher.
- Class B: Flammable liquids (petrol, oil, paint). Use CO2 or dry chemical extinguisher.
- Class C: Electrical fires. Use CO2 or dry powder extinguisher. Never use water.
- Class D: Metal fires (magnesium, sodium). Use dry sand or special dry powder.
- Class K: Cooking oils and fats. Use wet chemical extinguisher.""")

body(tb, """Fire Prevention Measures:
1. Proper storage of flammable materials in sealed, labelled containers.
2. Regular inspection and maintenance of electrical systems.
3. No smoking in hazardous areas.
4. Provision of adequate fire exits and escape routes.
5. Installation of smoke detectors and automatic sprinkler systems.
6. Regular fire drills and employee training.""")

body(tb, """Fire Extinguisher Operation (PASS Technique):
P - Pull the safety pin.
A - Aim at the base of the fire.
S - Squeeze the handle.
S - Sweep side to side at the base of the flame.""")

heading(tb, "Chapter 2: Personal Protective Equipment (PPE)", 14)

body(tb, """Personal Protective Equipment (PPE) refers to protective clothing, helmets, goggles, and other garments designed to protect the wearer's body from injury or infection. PPE is the last line of defence and must be used when engineering controls are not sufficient.""")

body(tb, """Types of PPE:
1. Head Protection: Hard hats / safety helmets to protect against falling objects and head injuries.
2. Eye Protection: Safety goggles and face shields to protect against chemical splashes and flying debris.
3. Hearing Protection: Earplugs and earmuffs used when noise levels exceed 85 dB.
4. Respiratory Protection: Dust masks (N95), half-face respirators, and self-contained breathing apparatus (SCBA) for chemical or dust environments.
5. Hand Protection: Gloves - latex for chemicals, leather for abrasion, insulated for electrical work.
6. Foot Protection: Safety boots with steel toe caps and anti-slip soles.
7. Body Protection: Coveralls, aprons, and high-visibility vests.""")

body(tb, """PPE Selection Criteria:
- Identify the hazard type (chemical, physical, biological).
- Assess exposure duration and frequency.
- Ensure correct fit and comfort for the worker.
- Verify PPE meets relevant standards (e.g., IS, ANSI, EN standards).
- Check PPE is regularly inspected, cleaned, and replaced when damaged.""")

heading(tb, "Chapter 3: Accident Investigation", 14)

body(tb, """Accident Investigation is a systematic process to determine the root cause of workplace accidents and prevent recurrence. Steps in accident investigation:
1. Secure the scene to prevent further injury.
2. Report the accident to supervisors and safety officers immediately.
3. Collect physical evidence and photographs.
4. Interview witnesses and the injured person.
5. Identify immediate causes (unsafe acts, unsafe conditions).
6. Identify root causes (management failures, lack of training).
7. Prepare a formal accident report with corrective actions.""")

body(tb, """Heinrich's Domino Theory states that accidents result from a sequence of five factors:
1. Social environment and ancestry
2. Fault of person
3. Unsafe act or condition (the key domino)
4. The accident
5. Injury
Removing the middle domino (unsafe act/condition) prevents injury.""")

tb.output("test_data/test_textbook.pdf")
print("Created: test_data/test_textbook.pdf")


# ─────────────────────────────────────────────────────────────────────────────
# 2. TEST QUESTION PAPER
#    Mix of: questions IN notes (should be answered) and NOT in notes (fallback)
# ─────────────────────────────────────────────────────────────────────────────
qp = FPDF()
qp.add_page()
qp.set_margins(15, 15, 15)

heading(qp, "Industrial Safety Engineering - Test Question Paper")
body(qp, "Duration: 2 Hours | Total Marks: 50")
body(qp, "Instructions: Answer all questions.")

heading(qp, "Section A - Short Answer (3 Marks Each)", 13)
body(qp, "1. [3 Marks] What are the three elements of the Fire Triangle? Explain briefly.")
body(qp, "2. [3 Marks] List any three classes of fire and their corresponding extinguishing agents.")
body(qp, "3. [3 Marks] What does the PASS technique stand for in fire extinguisher operation?")
body(qp, "4. [3 Marks] Define PPE and state why it is considered the last line of defence.")
body(qp, "5. [3 Marks] What is the maximum noise level (in dB) before hearing protection must be used?")

heading(qp, "Section B - Long Answer (14 Marks Each)", 13)
body(qp, "6. [14 Marks] Describe the types of PPE used in industrial settings. Include the hazards each type protects against.")
body(qp, "7. [14 Marks] Explain the steps involved in a workplace accident investigation. Reference Heinrich's Domino Theory in your answer.")

heading(qp, "Section C - Out of Scope Questions (Should Return Fallback)", 13)
body(qp, "8. [3 Marks] Explain the working principle of a nuclear reactor and its safety systems.")
body(qp, "9. [3 Marks] What are the main provisions of the Indian Contract Act, 1872?")
body(qp, "10. [3 Marks] Describe the photosynthesis process and its industrial applications.")

qp.output("test_data/test_qpaper.pdf")
print("Created: test_data/test_qpaper.pdf")


# ─────────────────────────────────────────────────────────────────────────────
# 3. TEST STUDENT ANSWER SHEET  (partial answers to simulate real evaluation)
# ─────────────────────────────────────────────────────────────────────────────
ans = FPDF()
ans.add_page()
ans.set_margins(15, 15, 15)

heading(ans, "Student Answer Sheet")
body(ans, "Student: Test Student | Roll No: 001 | Date: 24/06/2026")

heading(ans, "Section A Answers", 13)

body(ans, "Answer 1:")
body(ans, "The fire triangle consists of fuel, oxygen, and heat. All three are needed for fire. Removing any one stops the fire.")

body(ans, "Answer 2:")
body(ans, "Class A fires involve wood and paper, use water. Class B fires involve oil, use CO2. Class C is electrical fire.")

body(ans, "Answer 3:")
body(ans, "PASS stands for Pull, Aim, Squeeze, Sweep. You pull the pin and aim at the fire.")

body(ans, "Answer 4:")
body(ans, "PPE means Personal Protective Equipment like helmets and gloves. It is last line of defence because other methods should be tried first.")

body(ans, "Answer 5:")
body(ans, "I am not sure about the exact noise level. I think it is around 90 dB.")

heading(ans, "Section B Answers", 13)

body(ans, "Answer 6:")
body(ans, "PPE types include: hard hats for head protection against falling objects, safety goggles for eye protection, earplugs for noise, gloves for hand protection, and safety boots. Respirators are used for dust.")

body(ans, "Answer 7:")
body(ans, "Accident investigation involves securing the scene, reporting to supervisors, collecting evidence, and interviewing witnesses. Heinrich's theory says accidents happen in a chain. If you remove the unsafe act, the accident is prevented.")

heading(ans, "Section C", 13)
body(ans, "Answer 8: Not attempted.")
body(ans, "Answer 9: Not attempted.")
body(ans, "Answer 10: Not attempted.")

ans.output("test_data/test_answersheet.pdf")
print("Created: test_data/test_answersheet.pdf")

print("\nAll test PDFs created successfully in test_data/")
