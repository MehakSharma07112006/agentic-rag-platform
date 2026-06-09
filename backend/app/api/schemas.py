"""Pydantic request/response schemas for the API."""
from __future__ import annotations

from typing import Any, List, Optional

from pydantic import BaseModel


class QueryRequest(BaseModel):
    query: str


class IngestTextRequest(BaseModel):
    text: str
    title: str
    source_type: str = "text"  # text|markdown|code
    domain: Optional[str] = None


class IngestWebRequest(BaseModel):
    url: str
    domain: Optional[str] = None


class EvalItemIn(BaseModel):
    question: str
    expected_answer: str = ""
    relevant_refs: List[str] = []


class CreateDatasetRequest(BaseModel):
    name: str
    items: List[EvalItemIn] = []


class RunDatasetRequest(BaseModel):
    label: Optional[str] = None


class GenericResponse(BaseModel):
    ok: bool = True
    data: Any = None
