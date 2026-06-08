from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any


def make_run_id() -> str:
    return uuid.uuid4().hex


def hash_text(value: str | None) -> str | None:
    if value is None:
        return None

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def serialize_params(params: dict[str, Any] | None) -> str | None:
    if params is None:
        return None

    return json.dumps(
        params,
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )