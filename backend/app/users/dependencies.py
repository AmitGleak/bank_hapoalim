"""Demo authentication.

The caller sends `X-User: <username>`. The server looks the user up in the database
and derives role and branch from the stored row — the client never asserts its own
branch. A real deployment would replace this with SSO/JWT validation that yields the
same User object.
"""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select

from app.core.database import SessionDep
from app.users.models import User


async def current_user(
    session: SessionDep,
    x_user: Annotated[str | None, Header()] = None,
) -> User:
    if not x_user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "חסרה זהות משתמש (כותרת X-User)")
    user = await session.scalar(select(User).where(User.username == x_user))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "משתמש לא מוכר")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_roles(*roles: str):
    async def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"הפעולה דורשת תפקיד: {', '.join(roles)}")
        return user

    return Depends(checker)
