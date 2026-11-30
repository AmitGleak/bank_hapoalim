import uuid

from pydantic import BaseModel


class ProcessQueued(BaseModel):
    batch_id: uuid.UUID
    branch_id: str
    queued: list[str]
    already_in_flight: list[str]


class RetryQueued(BaseModel):
    deposit_id: str
    attempt_id: uuid.UUID
