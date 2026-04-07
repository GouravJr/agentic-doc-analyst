"""
Extraction Tool — The agent calls this to extract structured data from document text.
Finds dates, monetary amounts, emails, phone numbers, IBANs, and reference numbers.
"""

import re
from typing import Optional


PATTERNS = {
    "dates": [
        r"\b(\d{1,2}[./]\d{1,2}[./]\d{2,4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{1,2}\.\s*(?:Jan(?:uar)?|Feb(?:ruar)?|M[aä]r(?:z|ch)?|Apr(?:il)?|Mai|May|Jun[ie]?|Jul[iy]?|Aug(?:ust)?|Sep(?:tember)?|Okt(?:ober)?|Oct(?:ober)?|Nov(?:ember)?|Dez(?:ember)?|Dec(?:ember)?)\s*\.?\s*\d{2,4})\b",
    ],
    "amounts": [
        r"(?:EUR|€)\s*([\d.,]+(?:\.\d{2})?)",
        r"([\d.,]+)\s*(?:EUR|€)",
        r"\$\s*([\d.,]+(?:\.\d{2})?)",
        r"([\d.,]+)\s*(?:USD|\$)",
    ],
    "emails": [
        r"\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b",
    ],
    "phones": [
        r"(?:\+49|0049|0)\s*[\d\s/.-]{8,15}",
        r"\+\d{1,3}\s*[\d\s.-]{6,14}",
    ],
    "ibans": [
        r"\b([A-Z]{2}\d{2}\s*(?:\d{4}\s*){4,8}\d{0,4})\b",
    ],
    "reference_numbers": [
        r"(?:Rechnungs?(?:nummer|nr\.?)|Invoice\s*(?:No\.?|Number|#))\s*[:\s]*([A-Z0-9][\w-]{3,20})",
        r"(?:Bestell(?:nummer|nr\.?)|Order\s*(?:No\.?|Number|#))\s*[:\s]*([A-Z0-9][\w-]{3,20})",
    ],
}


def extract_structured_data(text: str) -> dict:
    """Extract all structured fields from document text."""
    results = {}
    for field_name, patterns in PATTERNS.items():
        matches = set()
        for pattern in patterns:
            found = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in found:
                cleaned = match.strip() if isinstance(match, str) else match
                if cleaned:
                    matches.add(cleaned)
        results[field_name] = sorted(matches)

    results["summary"] = {
        "total_fields_found": sum(len(v) for k, v in results.items() if k != "summary"),
        "has_financial_data": len(results.get("amounts", [])) > 0,
        "has_contact_info": len(results.get("emails", [])) + len(results.get("phones", [])) > 0,
        "language": _detect_language(text),
    }
    return results


def extract_key_value_pairs(text: str) -> list[dict]:
    """Extract key-value pairs from structured documents."""
    pairs = []
    kv_pattern = r"^([A-Za-zÄÖÜäöüß\s]{2,30})\s*:\s*(.+)$"
    for match in re.finditer(kv_pattern, text, re.MULTILINE):
        key = match.group(1).strip()
        value = match.group(2).strip()
        if 0 < len(value) < 200:
            pairs.append({"key": key, "value": value})
    return pairs


def _detect_language(text: str) -> str:
    german_words = ["und", "der", "die", "das", "ist", "für", "mit", "von", "Rechnung", "Datum"]
    english_words = ["the", "and", "for", "with", "from", "invoice", "date", "amount", "total"]
    text_lower = text.lower()
    de = sum(1 for w in german_words if f" {w} " in f" {text_lower} ")
    en = sum(1 for w in english_words if f" {w} " in f" {text_lower} ")
    return "de" if de > en else "en" if en > de else "unknown"
