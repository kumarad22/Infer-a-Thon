from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import balances, expenses, groups, invitations, members, messages
from app.core.config import settings

app = FastAPI(
    title="Group Expense Agent API",
    version="0.1.0",
    description="API for the group expense management MVP.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(groups.router)
app.include_router(members.router)
app.include_router(invitations.router)
app.include_router(messages.router)
app.include_router(expenses.router)
app.include_router(balances.router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
