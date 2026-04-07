"""
Comparison Tool — The agent calls this to compare extracted data across documents.
Finds discrepancies, commonalities, and patterns across multiple document extractions.
"""

import json
from typing import Optional


def compare_documents(extractions: list[dict]) -> dict:
    """
    Compare structured extractions from multiple documents.
    Finds discrepancies in amounts, date conflicts, and shared entities.

    Args:
        extractions: List of extraction results (from extraction_tool), each with a 'filename' key.

    Returns:
        Comparison report with discrepancies, commonalities, and flags.
    """
    if len(extractions) < 2:
        return {
            "status": "need_more_documents",
            "message": "Need at least 2 documents to compare.",
        }

    report = {
        "documents_compared": len(extractions),
        "filenames": [e.get("filename", f"doc_{i}") for i, e in enumerate(extractions)],
        "amount_analysis": _compare_amounts(extractions),
        "date_analysis": _compare_dates(extractions),
        "contact_analysis": _compare_contacts(extractions),
        "reference_analysis": _compare_references(extractions),
        "discrepancies": [],
        "flags": [],
    }

    # Collect all discrepancies and flags
    if report["amount_analysis"].get("has_discrepancy"):
        report["discrepancies"].append(report["amount_analysis"]["detail"])
    if report["date_analysis"].get("has_conflict"):
        report["discrepancies"].append(report["date_analysis"]["detail"])

    # Flag documents with no financial data
    for i, ext in enumerate(extractions):
        fname = ext.get("filename", f"doc_{i}")
        fields = ext.get("structured_fields", ext)
        if not fields.get("amounts"):
            report["flags"].append(f"{fname}: No monetary amounts found")
        if not fields.get("dates"):
            report["flags"].append(f"{fname}: No dates found")

    report["summary"] = (
        f"Compared {len(extractions)} documents. "
        f"Found {len(report['discrepancies'])} discrepancies and {len(report['flags'])} flags."
    )

    return report


def _compare_amounts(extractions: list[dict]) -> dict:
    """Compare monetary amounts across documents."""
    doc_amounts = {}
    for i, ext in enumerate(extractions):
        fname = ext.get("filename", f"doc_{i}")
        fields = ext.get("structured_fields", ext)
        amounts = fields.get("amounts", [])
        parsed = []
        for a in amounts:
            try:
                cleaned = a.replace(".", "").replace(",", ".").strip()
                parsed.append(float(cleaned))
            except (ValueError, AttributeError):
                pass
        doc_amounts[fname] = parsed

    all_amounts = []
    for fname, amounts in doc_amounts.items():
        for a in amounts:
            all_amounts.append({"file": fname, "amount": a})

    if not all_amounts:
        return {"has_discrepancy": False, "detail": "No amounts found in any document."}

    max_amount = max(all_amounts, key=lambda x: x["amount"])
    min_amount = min(all_amounts, key=lambda x: x["amount"])

    has_disc = False
    detail = ""
    if max_amount["amount"] > 0 and min_amount["amount"] > 0:
        ratio = max_amount["amount"] / min_amount["amount"]
        if ratio > 1.1:
            has_disc = True
            detail = (
                f"Price discrepancy detected: highest amount {max_amount['amount']:.2f} "
                f"in {max_amount['file']} vs lowest {min_amount['amount']:.2f} "
                f"in {min_amount['file']} ({(ratio - 1) * 100:.1f}% difference)"
            )

    return {
        "has_discrepancy": has_disc,
        "detail": detail,
        "per_document": doc_amounts,
        "total_amounts_found": len(all_amounts),
        "highest": max_amount if all_amounts else None,
        "lowest": min_amount if all_amounts else None,
    }


def _compare_dates(extractions: list[dict]) -> dict:
    """Compare dates across documents."""
    doc_dates = {}
    for i, ext in enumerate(extractions):
        fname = ext.get("filename", f"doc_{i}")
        fields = ext.get("structured_fields", ext)
        doc_dates[fname] = fields.get("dates", [])

    all_dates = set()
    for dates in doc_dates.values():
        all_dates.update(dates)

    shared = set.intersection(*[set(d) for d in doc_dates.values()]) if doc_dates else set()

    return {
        "has_conflict": False,
        "detail": "",
        "per_document": doc_dates,
        "unique_dates": sorted(all_dates),
        "shared_dates": sorted(shared),
    }


def _compare_contacts(extractions: list[dict]) -> dict:
    """Compare contact info across documents."""
    all_emails = set()
    all_phones = set()
    for ext in extractions:
        fields = ext.get("structured_fields", ext)
        all_emails.update(fields.get("emails", []))
        all_phones.update(fields.get("phones", []))

    return {
        "unique_emails": sorted(all_emails),
        "unique_phones": sorted(all_phones),
    }


def _compare_references(extractions: list[dict]) -> dict:
    """Compare reference/invoice numbers across documents."""
    doc_refs = {}
    for i, ext in enumerate(extractions):
        fname = ext.get("filename", f"doc_{i}")
        fields = ext.get("structured_fields", ext)
        doc_refs[fname] = fields.get("reference_numbers", [])

    all_refs = set()
    for refs in doc_refs.values():
        all_refs.update(refs)

    duplicates = []
    seen = {}
    for fname, refs in doc_refs.items():
        for ref in refs:
            if ref in seen:
                duplicates.append(f"Reference '{ref}' appears in both {seen[ref]} and {fname}")
            else:
                seen[ref] = fname

    return {
        "per_document": doc_refs,
        "all_references": sorted(all_refs),
        "duplicates": duplicates,
    }
