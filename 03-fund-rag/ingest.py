"""
Ingest PDS PDFs into a local Chroma vector database.
Usage:  python ingest.py [--folder data/pds] [--reset]
Needs:  pip install openai python-dotenv pypdf chromadb fonttools
        .env file containing OPENAI_API_KEY=sk-...
"""
import argparse
import re
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

load_dotenv()
client = OpenAI()

EMBED_MODEL = "text-embedding-3-small"   # must match ask.py
DB_PATH = Path(__file__).parent / "chroma_db"
COLLECTION = "pds"
CHUNK_CHARS = 2000   # characters per chunk
OVERLAP = 300        # characters repeated from the previous chunk
BATCH = 100          # chunks per embeddings request


# ---------- step 1: read ----------

def read_pages(pdf: Path) -> list[tuple[int, str]]:
    """Return (page number, text) for every page that has text."""
    reader = PdfReader(pdf)
    pages = []
    for page_no, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            pages.append((page_no, text))
    return pages


# ---------- step 2: chunk ----------

def chunk(text: str) -> list[str]:
    """Split one page's text into overlapping pieces."""
    pieces = []
    start = 0
    while start < len(text):
        pieces.append(text[start : start + CHUNK_CHARS])
        start += CHUNK_CHARS - OVERLAP
    return pieces


# ---------- step 3: embed ----------

def embed(texts: list[str]) -> list[list[float]]:
    """One API call: a list of texts in, a list of embeddings out (same order)."""
    response = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


# ---------- pipeline ----------

def main():
    parser = argparse.ArgumentParser(description="Load PDS PDFs into Chroma.")
    parser.add_argument("--folder", type=Path, default=Path("data/pds"), help="Folder of PDFs")
    parser.add_argument("--reset", action="store_true", help="Delete the collection and rebuild")
    args = parser.parse_args()

    pdfs = sorted(args.folder.glob("*.pdf"))
    if not pdfs:
        parser.exit(message=f"No PDFs found in {args.folder}\n")

    db = chromadb.PersistentClient(path=str(DB_PATH))
    if args.reset:
        try:
            db.delete_collection(COLLECTION)
            print("Deleted old collection")
        except Exception:
            pass
    collection = db.get_or_create_collection(COLLECTION)

    print("Step 1-2  reading and chunking")
    ids, docs, metas = [], [], []
    for pdf in pdfs:
        pages = read_pages(pdf)
        print(f"          {pdf.name}: {len(pages)} pages with text")
        for page_no, text in pages:
            for i, piece in enumerate(chunk(text)):
                ids.append(f"{pdf.stem}-p{page_no}-c{i}")
                docs.append(piece)
                metas.append({"source": pdf.name, "page": page_no})

    print(f"Step 3-4  embedding and storing {len(docs)} chunks")
    for start in range(0, len(docs), BATCH):
        end = start + BATCH
        collection.upsert(
            ids=ids[start:end],
            documents=docs[start:end],
            embeddings=embed(docs[start:end]),
            metadatas=metas[start:end],
        )
        print(f"          {min(end, len(docs))}/{len(docs)}")

    print(f"Done. '{COLLECTION}' holds {collection.count()} chunks in {DB_PATH}")


if __name__ == "__main__":
    main()