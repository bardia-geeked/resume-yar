import json
from collections.abc import Iterator


def sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def iter_sse(steps: Iterator[tuple[str, dict]]) -> Iterator[str]:
    for event, data in steps:
        yield sse_event(event, data)
