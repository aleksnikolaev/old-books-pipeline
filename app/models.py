"""Job models and status tracking."""

import json
import os
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class JobStatus(str, Enum):
    QUEUED = "queued"
    EXTRACTING = "extracting"
    OCR = "ocr"
    TRANSLATING = "translating"
    VERIFYING = "verifying"
    BUILDING_HTML = "building_html"
    BUILDING_PDF = "building_pdf"
    DONE = "done"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class JobState:
    job_id: str
    status: JobStatus = JobStatus.QUEUED
    quality: str = "standard"
    title: str = "Untitled"
    total_pages: int = 0
    current_page: int = 0
    step: str = ""
    error: str = ""
    created_at: float = field(default_factory=time.time)
    estimated_cost: float = 0.0
    book_type: str = "general"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    def save(self, jobs_dir: str):
        """Persist state to disk for resume support."""
        job_dir = os.path.join(jobs_dir, self.job_id)
        os.makedirs(job_dir, exist_ok=True)
        state_path = os.path.join(job_dir, "state.json")
        with open(state_path, "w") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, jobs_dir: str, job_id: str) -> Optional["JobState"]:
        """Load state from disk."""
        state_path = os.path.join(jobs_dir, job_id, "state.json")
        if not os.path.exists(state_path):
            return None
        with open(state_path, "r") as f:
            d = json.load(f)
        d["status"] = JobStatus(d["status"])
        return cls(**d)
