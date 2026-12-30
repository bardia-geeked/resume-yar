from typing import TypedDict


class IngestState(TypedDict, total=False):
    user_id: int
    run_id: int
    source: str
    raw_text: str
    github_username: str
    github_data: dict
    user_message: str
    history: list[dict]
    progress: list[str]
    job_id: int
    job_context: dict
    analysis: dict
    match: dict
    plan: dict
    resume: dict
    feedback_reply: str
