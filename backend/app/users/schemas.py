from pydantic import BaseModel


class UserOut(BaseModel):
    username: str
    role: str
    branch_id: str | None
