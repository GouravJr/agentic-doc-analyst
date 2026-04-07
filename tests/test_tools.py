"""Tests for agent tools."""

import pytest
from tools.agent_tools import extract_structured_data, compare_documents, list_uploaded_documents


class TestListDocuments:
    def test_empty_store(self):
        result = list_uploaded_documents.invoke({})
        assert "No documents" in result


class TestExtractStructuredData:
    def test_missing_doc(self):
        result = extract_structured_data.invoke({"doc_id": "nonexistent"})
        assert "not found" in result
