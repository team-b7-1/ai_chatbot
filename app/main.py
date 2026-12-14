from fastapi import FastAPI

app = FastAPI(title="AI 스무고개 API")


@app.get("/api/health")
def health():
    return {"status": "ok"}