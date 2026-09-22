import os
import time
from dotenv import load_dotenv
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

load_dotenv()

MD_FILES = [
    "schools/lasu/undergraduate/lasu_UG_data.md",
    "schools/lasu/undergraduate/lasu_course_requirements.md",
    "schools/lasu/undergraduate/lasu_iive_details.md",
    "schools/lasu/undergraduate/lasu_hostel.md",
    "schools/lasu/lasu_other_programs/lasu_jupeb.md",
    "schools/lasu/lasu_other_programs/lasu_part_time.md",
    "schools/lasu/lasu_other_programs/lasu_predegree.md",
]


def ingest_file(md_file: str, index, embeddings):
    if not os.path.exists(md_file):
        print(f"❌ File not found: {md_file}")
        return

    print(f"📖 Loading {md_file}...")
    loader = TextLoader(md_file, encoding="utf-8")
    documents = loader.load()

    splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=100)
    chunks = splitter.split_documents(documents)
    print(f"✅ {len(chunks)} chunks generated")

    # Delete existing vectors for this file
    try:
        index.delete(filter={"source": md_file})
        print(f"🧹 Cleared old vectors for {md_file}")
    except Exception:
        pass  # index may be empty on first run

    print(f"💾 Uploading to Pinecone...")
    PineconeVectorStore.from_documents(
        documents=chunks,
        embedding=embeddings,
        index_name=os.getenv("PINECONE_INDEX"),
    )
    print(f"✅ Done — {md_file}\n")
    time.sleep(1)  # small delay between files


def main():
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
    index = pc.Index(os.getenv("PINECONE_INDEX"))

    print(f"🚀 Ingesting {len(MD_FILES)} files into Pinecone...\n")
    for md_file in MD_FILES:
        ingest_file(md_file, index, embeddings)

    print("🎉 All files ingested successfully!")


if __name__ == "__main__":
    main()