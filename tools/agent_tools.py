"""
Agent Tools — The 5 capabilities the agent can use autonomously.

1. list_uploaded_documents - See what documents are available
2. read_document - Read the full text of a specific document
3. extract_structured_data - Pull dates, amounts, emails, IBANs from a document
4. search_across_documents - Semantic search across all documents
5. compare_documents - Compare specific fields across documents
"""

import re
import json
from langchain_core.tools import tool
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter

from tools.document_store import store
from agent.config import EMBEDDING_MODEL

# Lazy-loaded vector store
_vector_store = None
_embeddings = None


def _get_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
    return _embeddings


def _rebuild_vector_store():
    """Rebuild FAISS index from all documents in the store."""
    global _vector_store
    docs = store.get_all()
    if not docs:
        _vector_store = None
        return

    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
    all_chunks = []
    for doc in docs:
        chunks = splitter.create_documents(
            texts=[doc.text],
            metadatas=[{"doc_id": doc.doc_id, "filename": doc.filename}],
        )
        all_chunks.extend(chunks)

    _vector_store = FAISS.from_documents(all_chunks, _get_embeddings())


# ── Tool 1: List Documents ──
@tool
def list_uploaded_documents() -> str:
    """List all uploaded documents with their IDs, filenames, and page counts. Use this first to see what documents are available before reading or analyzing them."""
    docs = store.list_documents()
    if not docs:
        return "No documents uploaded yet."
    lines = [f"- {d['filename']} (ID: {d['doc_id']}, {d['pages']} pages, {d['chars']} chars)" for d in docs]
    return f"Uploaded documents ({len(docs)}):\n" + "\n".join(lines)


# ── Tool 2: Read Document ──
@tool
def read_document(doc_id: str) -> str:
    """Read the full extracted text of a specific document. Use the doc_id from list_uploaded_documents. Returns the complete text content."""
    doc = store.get(doc_id)
    if not doc:
        return f"Document '{doc_id}' not found. Use list_uploaded_documents to see available IDs."
    text = doc.text
    if len(text) > 4000:
        text = text[:4000] + f"\n\n... [truncated, {len(doc.text)} total chars]"
    return f"Document: {doc.filename}\nPages: {doc.pages}\nExtraction method: {doc.method}\n\n{text}"


# ── Tool 3: Extract Structured Data ──
@tool
def extract_structured_data(doc_id: str) -> str:
    """Extract structured data from a document: dates, monetary amounts, emails, phone numbers, IBANs, and reference numbers. Returns JSON."""
    doc = store.get(doc_id)
    if not doc:
        return f"Document '{doc_id}' not found."

    text = doc.text
    results = {}

    # Dates
    date_patterns = [
        r"\b(\d{1,2}[./]\d{1,2}[./]\d{2,4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
    ]
    dates = set()
    for p in date_patterns:
        dates.update(re.findall(p, text))
    results["dates"] = sorted(dates)

    # Amounts
    amount_patterns = [
        r"(?:EUR|€)\s*([\d.,]+)",
        r"([\d.,]+)\s*(?:EUR|€)",
        r"\$\s*([\d.,]+)",
        r"([\d.,]+)\s*(?:USD|\$)",
    ]
    amounts = set()
    for p in amount_patterns:
        amounts.update(re.findall(p, text, re.IGNORECASE))
    results["amounts"] = sorted(amounts)

    # Emails
    results["emails"] = sorted(set(re.findall(
        r"\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b", text
    )))

    # Phones
    results["phones"] = sorted(set(re.findall(
        r"(?:\+49|0049|0)\s*[\d\s/.-]{8,15}", text
    )))

    # IBANs
    results["ibans"] = sorted(set(re.findall(
        r"\b([A-Z]{2}\d{2}\s*(?:\d{4}\s*){4,8}\d{0,4})\b", text
    )))

    # Reference numbers
    ref_patterns = [
        r"(?:Rechnungs?(?:nummer|nr\.?)|Invoice\s*(?:No\.?|Number|#))\s*[:\s]*([A-Z0-9][\w-]{3,20})",
        r"(?:Bestell(?:nummer|nr\.?)|Order\s*(?:No\.?|Number|#))\s*[:\s]*([A-Z0-9][\w-]{3,20})",
    ]
    refs = set()
    for p in ref_patterns:
        refs.update(re.findall(p, text, re.IGNORECASE))
    results["reference_numbers"] = sorted(refs)

    # Key-value pairs
    kv_pairs = []
    for match in re.finditer(r"^([A-Za-z\u00C0-\u017F\s]{2,30})\s*:\s*(.+)$", text, re.MULTILINE):
        key, value = match.group(1).strip(), match.group(2).strip()
        if 0 < len(value) < 200:
            kv_pairs.append({"key": key, "value": value})
    results["key_value_pairs"] = kv_pairs[:20]

    total = sum(len(v) for k, v in results.items() if isinstance(v, list))
    return f"Extracted data from {doc.filename} ({total} fields found):\n{json.dumps(results, indent=2, ensure_ascii=False)}"


# ── Tool 4: Search Across Documents ──
@tool
def search_across_documents(query: str) -> str:
    """Search across all uploaded documents for information relevant to a query. Uses semantic search to find the most relevant passages. Returns the top matching text chunks with their source document."""
    if store.count() == 0:
        return "No documents uploaded yet."

    _rebuild_vector_store()
    if _vector_store is None:
        return "Could not build search index."

    results = _vector_store.similarity_search_with_score(query, k=5)
    if not results:
        return f"No results found for: {query}"

    lines = []
    for i, (doc, score) in enumerate(results):
        lines.append(
            f"Result {i+1} (relevance: {1 - score:.2f}) from {doc.metadata.get('filename', 'unknown')}:\n"
            f"{doc.page_content[:500]}\n"
        )
    return "\n---\n".join(lines)


# ── Tool 5: Compare Documents ──
@tool
def compare_documents(field: str) -> str:
    """Compare a specific field or topic across all uploaded documents. For example, use field='amounts' to compare monetary values, 'dates' for deadlines, 'vendor' to compare vendor info, or any custom topic like 'payment terms' or 'pricing'. The tool extracts and compares the specified information from each document side by side."""
    docs = store.get_all()
    if len(docs) < 2:
        return "Need at least 2 documents to compare. Currently have: " + str(store.count())

    comparison = []
    for doc in docs:
        entry = {"filename": doc.filename, "doc_id": doc.doc_id}

        if field.lower() in ("amounts", "prices", "pricing", "costs", "money"):
            amounts = re.findall(r"(?:EUR|€)\s*([\d.,]+)|([\d.,]+)\s*(?:EUR|€)", doc.text, re.IGNORECASE)
            flat = [a[0] or a[1] for a in amounts]
            entry["amounts_found"] = flat if flat else ["none found"]
        elif field.lower() in ("dates", "deadlines", "due dates"):
            dates = re.findall(r"\b(\d{1,2}[./]\d{1,2}[./]\d{2,4})\b", doc.text)
            dates += re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", doc.text)
            entry["dates_found"] = sorted(set(dates)) if dates else ["none found"]
        elif field.lower() in ("emails", "contacts", "contact"):
            emails = re.findall(r"\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b", doc.text)
            entry["emails_found"] = sorted(set(emails)) if emails else ["none found"]
        else:
            # Generic: search for the field keyword in the text
            lines = doc.text.split("\n")
            relevant = [l.strip() for l in lines if field.lower() in l.lower()]
            entry[f"lines_mentioning_{field}"] = relevant[:10] if relevant else [f"'{field}' not found in this document"]

        comparison.append(entry)

    return f"Comparison of '{field}' across {len(docs)} documents:\n{json.dumps(comparison, indent=2, ensure_ascii=False)}"


# All tools for the agent
ALL_TOOLS = [
    list_uploaded_documents,
    read_document,
    extract_structured_data,
    search_across_documents,
    compare_documents,
]
