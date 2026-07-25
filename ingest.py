import os
import time
from dotenv import load_dotenv
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

load_dotenv()

MD_FILE = "schools/lasu/undergraduate/lasu_course_requirements.md"
CHROMA_DIR = "./chroma_db"
BATCH_SIZE = 50  # embed 50 chunks at a time, well under the 100/min cap


def ingest_with_retry(vector_store, chunks, batch_size=BATCH_SIZE, delay=40):
    """Embed in small batches with a pause between each to avoid quota errors."""
    total = len(chunks)
    for i in range(0, total, batch_size):
        batch = chunks[i: i + batch_size]
        print(f"  💾 Embedding batch {i // batch_size + 1} "
              f"({i + 1}–{min(i + batch_size, total)} of {total})...")
        vector_store.add_documents(batch)
        if i + batch_size < total:
            print(f"  ⏳ Pausing {delay}s to respect rate limit...")
            time.sleep(delay)


def ingest_md_to_vector_db():
    if not os.path.exists(MD_FILE):
        print(f"❌ ERROR: Could not find '{MD_FILE}'")
        return

    print(f"📖 Loading {MD_FILE}...")
    loader = TextLoader(MD_FILE, encoding="utf-8")
    raw_documents = loader.load()
    print(f"✅ Loaded {len(raw_documents)} document(s).")

    print("✂️ Splitting into chunks...")
    splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=100)
    chunks = splitter.split_documents(raw_documents)
    print(f"✅ {len(chunks)} chunks generated.")

    print("🧠 Initializing embeddings...")
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    vector_store = Chroma(persist_directory=CHROMA_DIR, embedding_function=embeddings)

    print(f"🧹 Clearing old chunks from '{MD_FILE}'...")
    vector_store._collection.delete(where={"source": MD_FILE})

    print(f"💾 Ingesting {len(chunks)} chunks in batches of {BATCH_SIZE}...")
    ingest_with_retry(vector_store, chunks)

    print(f"🎉 Done. '{MD_FILE}' fully ingested into {CHROMA_DIR}.")


if __name__ == "__main__":
    ingest_md_to_vector_db()