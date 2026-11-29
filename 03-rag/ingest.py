"""Ingest pipeline: read notes, split them into chunks, embed and load into ChromaDB."""
from pathlib import Path

import chromadb

from embeddings import EmbeddingClient

DATA_DIR = Path("data")
COLLECTION = "qa_notes"


def parse_note(path: Path) -> tuple[dict, str]:
    """Split a note into front-matter metadata and the Markdown body."""
    text = path.read_text(encoding="utf-8")
    _, header, body = text.split("---", 2)
    meta = {}
    for line in header.strip().splitlines():
        key, value = line.split(": ", 1)  # split once: titles can contain ": "
        meta[key] = value.strip("[]")
    return meta, body.strip()


def split_into_chunks(body: str) -> list[tuple[str, str]]:
    """One chunk per '## ' section, so every chunk holds one complete idea."""
    chunks, section, lines = [], None, []
    for line in body.splitlines():
        if line.startswith("## "):
            if section and lines:
                chunks.append((section, "\n".join(lines).strip()))
            section, lines = line[3:].strip(), []
        elif section:
            lines.append(line)
    if section and lines:
        chunks.append((section, "\n".join(lines).strip()))
    return chunks


def main():
    embedder = EmbeddingClient()
    client = chromadb.HttpClient(host="localhost", port=8000)
    try:
        client.delete_collection(COLLECTION)  # rebuild from scratch on every run
    except Exception:
        pass
    collection = client.create_collection(
        name=COLLECTION,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )

    ids, documents, metadatas = [], [], []
    notes = sorted(DATA_DIR.glob("*.md"))
    for path in notes:
        meta, body = parse_note(path)
        for number, (section, content) in enumerate(split_into_chunks(body), start=1):
            ids.append(f"{meta['id']}-{number}")
            # Title and section go into the text, so a chunk makes sense on its own.
            documents.append(f"{meta['title']} / {section}\n{content}")
            metadatas.append({
                "note_id": meta["id"],
                "title": meta["title"],
                "category": meta["category"],
                "tags": meta["tags"],
                "level": meta["level"],
                "section": section,
                "file": path.name,
            })

    embeddings = embedder.embed(documents)
    collection.add(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
    print(f"notes: {len(notes)}, chunks: {collection.count()}, vector size: {len(embeddings[0])}")


if __name__ == "__main__":
    main()