from fastapi import FastAPI

app = FastAPI(
    title="Group Expense Agent API",
    version="0.1.0",
    description="API for the group expense management MVP.",
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
