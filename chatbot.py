from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
import requests
import sys

OLLAMA_BASE_URL = "http://localhost:11434"
CHAT_MODEL = "gemma2:2b"

def generate_chat_response(prompt):
    url = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {
        "model": CHAT_MODEL,
        "prompt": prompt,
        "stream": False
    }
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        if "response" in data:
            return data["response"].strip()
        else:
            raise ValueError("Malformed response from Ollama API: 'response' key missing.")
    except requests.exceptions.ConnectionError:
        print("\nError: Failed to connect to Ollama. Is it running?")
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}")
        return "Failed to generate response."

# ==========================
# LOAD EMBEDDING MODEL
# ==========================
print("Loading embeddings...")
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

# ==========================
# LOAD VECTOR DATABASE
# ==========================
print("Loading vector database (Chroma)...")
try:
    vector_store = Chroma(
        persist_directory="chroma_db",
        embedding_function=embeddings
    )
except Exception as e:
    print(f"Error loading vector DB: {e}")
    sys.exit(1)

print("\nIndustrial Safety RAG Chatbot Started (Ollama gemma2:2b)!")
print("Type 'exit' to quit.\n")

while True:
    try:
        question = input("You: ")
    except KeyboardInterrupt:
        print("\nGoodbye!")
        break

    if question.lower() == "exit":
        print("Goodbye!")
        break

    if not question.strip():
        continue

    # Retrieve relevant chunks
    docs = vector_store.similarity_search(
        question,
        k=5
    )

    # Combine retrieved text
    context = "\n\n".join(
        doc.page_content for doc in docs
    )

    prompt = f"""You are an educational assistant.

Answer ONLY from the provided textbook context.

If the answer is not found in the textbook context, respond exactly:
"I could not find this information in the selected textbook."

Do not use external knowledge.

TEXTBOOK CONTEXT:
{context}

QUESTION:
{question}

ANSWER:
"""

    print("Thinking...")
    response_text = generate_chat_response(prompt)
    print(f"\nBot:\n{response_text}\n")