import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core import Base, engine
from .routers import auth, finance, intelligence

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
Base.metadata.create_all(engine)

app = FastAPI(title="FinControl AI", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth.router, finance.router, intelligence.router):
    app.include_router(r)


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}
