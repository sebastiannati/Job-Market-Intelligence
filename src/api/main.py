from fastapi import FastAPI
from contextlib import asynccontextmanager
from src.transformation.llm import LLMExtractor
from src.api.endpoints import health, offers

import ollama
from fastapi import APIRouter,HTTPException

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.extractor = LLMExtractor()   # exécuté au démarrage
    yield                                  # l'API tourne ici
                                           # après le yield : code d'arrêt (rien pour nous)


inference_app = FastAPI(title="Job Market Intelligence Inference API",lifespan=lifespan)

inference_app.include_router(health.router)
inference_app.include_router(offers.router)