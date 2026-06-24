from flask import Flask, render_template, request, jsonify, send_file, session
import io
import re
import uuid
import shutil
import time
from fpdf import FPDF
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
import requests
import os
from dotenv import load_dotenv
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def extract_questions_from_text(text):
    """
    Multi-strategy question extractor — robust against small LLM formatting.

    Strategy 1: Direct regex — looks for numbered questions like:
      1. Question text     or    Q1:    or    1)   etc.
    This works without calling the LLM at all.

    Strategy 2 (fallback): Ask the LLM to output a simple numbered list,
    then split on newlines instead of a custom delimiter.
    """
    # ── Strategy 1: Regex-based direct extraction ──────────────────────────
    # Match lines that start with a question number (1. / 1) / Q1. / Q1: )
    # followed by at least 10 characters of content.
    pattern = re.compile(
        r'^(?:Q\s*)?(?P<num>\d{1,2})[.):]\s*(?P<qtext>.{10,})',
        re.MULTILINE
    )
    matches = pattern.findall(text)
    if matches:
        questions = []
        for _, qtext in matches:
            # Try to find marks in brackets like [3 Marks] or (14 marks)
            marks_match = re.search(r'[\[(](\d+)\s*[Mm]arks?[)\]]', qtext)
            if marks_match:
                marks = marks_match.group(1)
                qtext_clean = qtext
            else:
                marks = "?"
                qtext_clean = qtext
            questions.append(f"[{marks} Marks] {qtext_clean.strip()}")
        if questions:
            return questions, None  # (questions, error)

    # ── Strategy 2: LLM numbered-list extraction ────────────────────────────
    return None, "regex"  # Signal caller to try LLM

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24))

# Ollama configuration
OLLAMA_BASE_URL = "http://localhost:11434"
CHAT_MODEL = "gemma2:2b"
EVALUATION_MODEL = "gemma2:2b"

# Fallback message used across all grounded prompts
NOT_IN_NOTES = "This information is not available in the uploaded notes."

# Cache embeddings globally (one-time load on startup)
print("Initializing global embeddings model...")
global_embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)
print("Embeddings model ready.")

# Chroma DB collection cache — keyed by user session_id to ensure isolation
chroma_cache = {}


# --------------------------------------------------------------------------- #
# Session helpers
# --------------------------------------------------------------------------- #

def get_user_session_id():
    """Return the unique session ID for this browser session, creating one if needed."""
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']


def get_db_dir():
    """Return the filesystem path of this session's Chroma database directory."""
    return f"chroma_db_{get_user_session_id()}"


def get_chroma_db():
    """Load (or create) the session-isolated Chroma DB for the current user."""
    session_id = get_user_session_id()
    if session_id not in chroma_cache:
        db_dir = get_db_dir()
        chroma_cache[session_id] = Chroma(
            persist_directory=db_dir,
            embedding_function=global_embeddings
        )
    return chroma_cache[session_id]


def session_has_db():
    """Return True only if this session has a real Chroma database on disk."""
    return os.path.exists(get_db_dir())


# --------------------------------------------------------------------------- #
# Ollama helpers
# --------------------------------------------------------------------------- #

def generate_chat_response(prompt):
    url = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {"model": CHAT_MODEL, "prompt": prompt, "stream": False}
    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        if "response" in data:
            return data["response"].strip()
        raise ValueError("Malformed response from Ollama: 'response' key missing.")
    except requests.exceptions.Timeout:
        print("Error: Ollama chat generation timed out.")
        raise Exception("Ollama chat generation timed out. Please try again.")
    except requests.exceptions.ConnectionError:
        print("Error: Cannot connect to Ollama.")
        raise Exception("Cannot connect to Ollama. Is it running?")
    except Exception as e:
        print(f"Chat generation error: {e}")
        raise Exception(f"Failed to generate chat response: {e}")


def generate_evaluation_response(prompt):
    url = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {"model": EVALUATION_MODEL, "prompt": prompt, "stream": False}
    try:
        response = requests.post(url, json=payload, timeout=300)
        response.raise_for_status()
        data = response.json()
        if "response" in data:
            return data["response"].strip()
        raise ValueError("Malformed response from Ollama: 'response' key missing.")
    except requests.exceptions.Timeout:
        print("Error: Ollama evaluation generation timed out.")
        raise Exception("Ollama evaluation generation timed out. Please try again.")
    except requests.exceptions.ConnectionError:
        print("Error: Cannot connect to Ollama.")
        raise Exception("Cannot connect to Ollama. Is it running?")
    except Exception as e:
        print(f"Evaluation generation error: {e}")
        raise Exception(f"Failed to generate evaluation response: {e}")


# --------------------------------------------------------------------------- #
# Startup validation
# --------------------------------------------------------------------------- #

def verify_ollama():
    print("Verifying Ollama server and required models...")
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            has_gemma = any("gemma2:2b" in n for n in model_names)
            if has_gemma:
                print("Ollama verified. Model 'gemma2:2b' is available.")
            else:
                print("WARNING: gemma2:2b not found. Run: ollama pull gemma2:2b")
        else:
            print(f"Ollama API returned status {response.status_code}.")
    except Exception:
        print("Ollama server is not running. Start it with: ollama serve")


verify_ollama()


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #

@app.route("/")
def index():
    # Ensure the session is initialised on first visit
    get_user_session_id()
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_files():
    if 'files' not in request.files:
        return jsonify({"response": "No file part in the request."}), 400

    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({"response": "No files selected."}), 400

    all_text = ""
    try:
        for file in files:
            if file and file.filename.lower().endswith('.pdf'):
                reader = PdfReader(file)
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        all_text += text

        if not all_text.strip():
            return jsonify({"response": "Could not extract text from the provided PDFs. "
                                        "Please ensure the files are text-based (not scanned images)."}), 400

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1500,
            chunk_overlap=200
        )
        chunks = text_splitter.split_text(all_text)

        session_id = get_user_session_id()
        db_dir = get_db_dir()

        # Evict any cached handle so a fresh DB is built
        if session_id in chroma_cache:
            del chroma_cache[session_id]

        # Build a fresh session-isolated Chroma collection
        vector_store = Chroma.from_texts(
            chunks,
            embedding=global_embeddings,
            persist_directory=db_dir
        )
        chroma_cache[session_id] = vector_store

        return jsonify({"response": f"Successfully processed {len(files)} file(s) "
                                    f"and built your private knowledge base."}), 200

    except Exception as e:
        return jsonify({"response": f"Error processing PDFs: {str(e)}"}), 500


@app.route("/clear_db", methods=["POST"])
def clear_db():
    session_id = get_user_session_id()
    db_dir = get_db_dir()
    try:
        # Drop the Chroma collection if an in-memory handle exists
        if session_id in chroma_cache:
            try:
                chroma_cache[session_id].delete_collection()
            except Exception as ex:
                print(f"Warning: could not delete Chroma collection: {ex}")
            del chroma_cache[session_id]

        # Remove the persisted directory for this session only
        if os.path.exists(db_dir):
            for attempt in range(3):
                try:
                    shutil.rmtree(db_dir)
                    break
                except Exception as ex:
                    print(f"Retry {attempt + 1} removing {db_dir}: {ex}")
                    time.sleep(0.5)

        return jsonify({"response": "Knowledge base cleared successfully. "
                                    "You can upload new notes at any time."}), 200
    except Exception as e:
        return jsonify({"response": f"Error clearing knowledge base: {str(e)}"}), 500


@app.route("/chat", methods=["POST"])
def chat():
    if not session_has_db():
        return jsonify({"response": "Please upload your study notes first before asking questions."}), 400

    data = request.get_json()
    question = data.get("message", "").strip()

    if not question:
        return jsonify({"response": "No question provided."}), 400

    try:
        vector_store = get_chroma_db()
        docs = vector_store.similarity_search(question, k=5)

        if not docs:
            return jsonify({"response": NOT_IN_NOTES})

        context = "\n\n".join(doc.page_content for doc in docs)

        prompt = f"""You are a secure academic study assistant.

STRICT RULES you MUST follow without exception:
1. Answer ONLY using the RETRIEVED NOTES provided below.
2. Do NOT use any external knowledge, training data, or assumptions.
3. Do NOT guess, infer, or hallucinate any facts not explicitly present in the notes.
4. If the notes do not contain enough information to answer the question, respond with EXACTLY this sentence and nothing else:
   "{NOT_IN_NOTES}"
5. Never mix note content with general knowledge.

RETRIEVED NOTES:
{context}

QUESTION:
{question}

ANSWER (based only on the notes above):"""

        response_text = generate_chat_response(prompt)
        return jsonify({"response": response_text})

    except Exception as e:
        return jsonify({"response": f"Error generating response: {e}"}), 500


@app.route("/generate_key", methods=["POST"])
def generate_key():
    if not session_has_db():
        return jsonify({"response": "Error: Please upload a textbook before generating an answer key."}), 400

    if 'file' not in request.files:
        return jsonify({"response": "No question paper file provided."}), 400

    file = request.files['file']
    if not file or file.filename == '':
        return jsonify({"response": "No file selected."}), 400

    try:
        reader = PdfReader(file)
        text = ""
        for page in reader.pages:
            t = page.extract_text()
            if t:
                text += t

        if not text.strip():
            return jsonify({"response": "Could not extract text from the question paper PDF."}), 400

        # Step 1: Extract questions using multi-strategy extractor
        questions, signal = extract_questions_from_text(text)

        if signal == "regex" or not questions:
            # Regex found nothing — fall back to LLM with numbered list format
            try:
                extraction_prompt = f"""You are an assistant that extracts exam questions from a question paper.

Extract ALL distinct questions from the text below. For each question:
- Include the marks in brackets at the start, e.g. [3 Marks]
- Output ONE question per line, numbered: 1. 2. 3. etc.
- Do NOT use special separators, markdown headers, or bullet points.
- Do NOT include general instructions or section headers.
- If no questions found, write: NO_QUESTIONS_FOUND

QUESTION PAPER TEXT:
{text}

Output (one question per line, numbered):"""

                extracted_text = generate_evaluation_response(extraction_prompt).strip()

                if not extracted_text or "NO_QUESTIONS_FOUND" in extracted_text:
                    return jsonify({"response": "Could not detect questions. Ensure the file contains clear exam questions."}), 400

                # Parse numbered lines: "1. [3 Marks] What is..."
                parsed = []
                for line in extracted_text.splitlines():
                    line = line.strip()
                    # Strip leading number like "1." or "1)"
                    cleaned = re.sub(r'^\d{1,2}[.):]\s*', '', line).strip()
                    if len(cleaned) > 5:
                        parsed.append(cleaned)

                # Also try ||| split in case model still used it
                if not parsed and '|||' in extracted_text:
                    parsed = [q.strip() for q in extracted_text.split('|||') if len(q.strip()) > 5]

                questions = parsed

            except Exception as e:
                return jsonify({"response": f"Error extracting questions: {str(e)}"}), 500

        if not questions:
            return jsonify({"response": "No valid questions could be extracted from the question paper."}), 400

        # Cap at 5 questions — gemma2:2b is slow; per-question generation keeps each call under 60s
        questions = questions[:5]
        print(f"[generate_key] Answering {len(questions)} questions (per-question mode).")

        vector_store = get_chroma_db()
        final_answer_key = "## Generated Answer Key\n\n"

        # Step 2: Generate answers ONE QUESTION AT A TIME to avoid timeout
        for i, q in enumerate(questions, 1):
            docs = vector_store.similarity_search(q, k=3)
            context = "\n".join(doc.page_content for doc in docs)

            answer_prompt = f"""You are a secure academic assistant generating a model answer.

STRICT RULES:
1. Answer ONLY using the PROVIDED NOTES below.
2. Do NOT use external knowledge or assumptions.
3. If the notes do not contain the answer, write EXACTLY: "{NOT_IN_NOTES}"
4. Keep depth proportional to marks (brief for 1-3 marks, detailed for 6+ marks).

PROVIDED NOTES:
{context}

QUESTION:
{q}

Write the answer and a short rubric below:
**Q{i}: {q}**

[Answer from notes only]

*Suggested Rubric:*
- [Key point 1]: [Marks]
- [Key point 2]: [Marks]

---"""
            try:
                ans = generate_evaluation_response(answer_prompt)
                final_answer_key += ans.strip() + "\n\n"
                print(f"[generate_key] Q{i} answered.")
            except Exception as e:
                final_answer_key += f"**Q{i}: {q}**\n\nError generating answer: {e}\n\n---\n\n"
                print(f"[generate_key] Q{i} error: {e}")

        return jsonify({"response": final_answer_key}), 200

    except Exception as e:
        return jsonify({"response": f"Error generating answer key: {str(e)}"}), 500


@app.route("/evaluate_sheet", methods=["POST"])
def evaluate_sheet():
    if 'file' not in request.files:
        return jsonify({"response": "No answer sheet file provided."}), 400

    file = request.files['file']
    if not file or file.filename == '':
        return jsonify({"response": "No file selected."}), 400

    answer_key = request.form.get("answer_key", "").strip()
    strictness = request.form.get("strictness", "Medium")

    if not answer_key:
        return jsonify({"response": "No answer key provided. Please generate an answer key first."}), 400

    try:
        reader = PdfReader(file)
        student_text = ""
        for page in reader.pages:
            t = page.extract_text()
            if t:
                student_text += t

        if not student_text.strip():
            return jsonify({"response": "Could not extract text from the student answer sheet."}), 400

        strictness_rules = {
            "Hard": "Be very strict. Award full marks only if the student's answer covers all rubric points with correct terminology. Deduct marks for any missing detail.",
            "Medium": "Apply standard grading. Balance terminology with conceptual understanding. Award partial marks reasonably.",
            "Liberal": "Be lenient. If the student shows understanding of core concepts or uses related keywords, award partial marks even if phrasing is imperfect."
        }
        rule = strictness_rules.get(strictness, strictness_rules["Medium"])

        prompt = f"""You are a secure academic evaluator. Evaluate the student's answer sheet against the provided answer key.

STRICT RULES:
1. Base your evaluation ONLY on the answer key content.
2. Do NOT award marks for content not supported by the answer key.
3. Clearly show what the student wrote versus what was expected.

ANSWER KEY:
{answer_key}

STUDENT'S ANSWER SHEET:
{student_text}

STRICTNESS: {strictness}
STRICTNESS RULE: {rule}

OUTPUT FORMAT — repeat this exact structure for EVERY question found in the answer key:

---
**Question [Number]**

**Marks Awarded:** [X / Y]

**Correct Answer:**
[The correct answer from the answer key]

**Student Answer:**
[What the student actually wrote, or "Not attempted" if missing]

**Missing Points:**
- [Point the student missed, or "None - full marks" if complete]

**Suggestions:**
- [Specific improvement suggestion]

---

After all questions, provide:

## Total Score: [Total Awarded] / [Total Possible]

**Overall Feedback:** [Brief comment on overall performance and key areas for improvement]
"""

        response_text = generate_evaluation_response(prompt)
        return jsonify({"response": response_text}), 200

    except Exception as e:
        return jsonify({"response": f"Error evaluating sheet: {str(e)}"}), 500


@app.route("/download_pdf", methods=["POST"])
def download_pdf():
    try:
        data = request.get_json()
        content = data.get("content", "No content provided")
        filename = data.get("filename", "Report.pdf")

        pdf = FPDF()
        pdf.add_page()
        pdf.set_left_margin(15)
        pdf.set_right_margin(15)
        pdf.set_top_margin(15)

        # Clean unicode characters unsupported by basic PDF fonts
        replacements = {
            '\u2013': '-', '\u2014': '-',
            '\u2018': "'", '\u2019': "'",
            '\u201c': '"', '\u201d': '"',
            '\u2022': '*', '\u2192': '->',
            '\u03b1': 'alpha', '\u03b2': 'beta', '\u03b3': 'gamma',
        }
        for orig, rep in replacements.items():
            content = content.replace(orig, rep)

        safe_content = content.encode('latin-1', 'replace').decode('latin-1')
        lines = safe_content.split('\n')

        for line in lines:
            s = line.strip()
            if not s:
                pdf.ln(4)
                continue

            if s.startswith('###'):
                pdf.set_font("Arial", 'B', 12)
                pdf.multi_cell(0, 7, s.lstrip('#').strip())
                pdf.ln(2)
            elif s.startswith('##'):
                pdf.set_font("Arial", 'B', 14)
                pdf.ln(3)
                pdf.multi_cell(0, 8, s.lstrip('#').strip())
                pdf.ln(2)
            elif s.startswith('#'):
                pdf.set_font("Arial", 'B', 16)
                pdf.ln(4)
                pdf.multi_cell(0, 9, s.lstrip('#').strip())
                pdf.ln(3)
            elif s.startswith('---'):
                pdf.ln(2)
                pdf.cell(0, 1, '', border='T')
                pdf.ln(3)
            elif s.startswith('*') or s.startswith('-'):
                pdf.set_font("Arial", size=11)
                pdf.cell(5, 6, chr(149), border=0)
                pdf.multi_cell(0, 6, s.lstrip('*-').strip())
            else:
                pdf.set_font("Arial", size=11)
                pdf.multi_cell(0, 6, s.replace('**', ''))

        pdf_bytes = pdf.output(dest='S').encode('latin-1')
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({"response": f"Error creating PDF: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=False, use_reloader=False)