import ollama
from fastapi import APIRouter, HTTPException

MODEL = "qwen3:14b"

router = APIRouter(tags=["health"])

@router.get("/health")
def health():
    try:
        models = [m.model for m in ollama.list().models]
    except Exception as e:
        raise HTTPException(status_code=503, detail="Ollama est injoignable") from e

    if MODEL not in models:
        raise HTTPException(
            status_code=503,
            detail=f"Modèle {MODEL} absent, faites `ollama pull {MODEL}`",
        )

    return {"status": "ok", "model": MODEL}