"""
Routes d'analyse d'une offre d'emploi.

Place dans l'API :
    main.py    crée l'application, charge LLMExtractor une fois et branche ce routeur
    schema.py  valide l'entrée (*In) et filtre la sortie (*Out)
    offers.py  fait le lien entre les deux : offre -> DataFrame -> LLMExtractor -> réponse
    llm.py     contient toute la logique du LLM, partagée avec pipeline.py

Les routes restent courtes exprès : la logique est dans LLMExtractor, donc l'API et le
pipeline utilisent les mêmes prompts.
"""

import pandas as pd
from fastapi import APIRouter, HTTPException, Request

from src.api.schema import (
    AnalyzeIn,
    OfferIn,
    OfferOut,
)
from src.transformation.clean import clean_stack, to_set

# Groupe de routes, branché dans main.py avec include_router.
# prefix : ajouté devant chaque chemin ("/seniority" devient "/offers/seniority").
# tags : titre de la section dans /docs.
router = APIRouter(prefix="/offers", tags=["offers"])


# ---------------------------------------------------------------- Fonctions communes

def _to_dataframe(offer: OfferIn) -> pd.DataFrame:
    """LLMExtractor travaille sur des DataFrames : une offre = un DataFrame d'une ligne."""
    return pd.DataFrame([offer.model_dump()])


def _first_row(result: pd.DataFrame) -> dict:
    """Récupère l'unique ligne du résultat sous forme de dictionnaire.

    LLMExtractor range les échecs dans une colonne `erreur` pour ne pas interrompre un batch.
    Dans une API, le client doit voir l'échec : on le convertit en erreur 503.
    """
    row = result.iloc[0].to_dict()
    if "erreur" in row:
        raise HTTPException(status_code=503, detail=f"Échec du LLM : {row['erreur']}")
    return row


def _clean_stacks(row: dict) -> dict:
    """Normalise les technologies avec les mêmes fonctions que `clean_df()` dans le pipeline.

    Exemple : "spark" devient "Apache Spark", et les termes de EXCLUDED sont retirés.
    On n'appelle pas `clean_df()` lui-même : il attend aussi l'entreprise, le lieu, etc.
    """
    for column in ("stack_required", "stack_desired"):
        # clean_stack renvoie un set (sans ordre) : sorted donne une liste stable pour le JSON
        row[column] = sorted(clean_stack(to_set(row[column])), key=str.casefold)
    return row


# ---------------------------------------------------------------- Routes
# Fonctionnement de la route :
# - `offer: XxxIn` : FastAPI valide le JSON reçu avant d'entrer dans la fonction.
# - `request.app.state.extractor` : l'instance unique créée au démarrage dans main.py.
# - `response_model` : FastAPI ne garde que les champs du schéma de sortie.
# - `def` et non `async def` : l'appel à Ollama est bloquant. FastAPI exécute les routes
#   `def` dans un thread séparé, donc le serveur continue de répondre pendant l'attente.



@router.post("/analyze", response_model=OfferOut)
def analyze(offer: AnalyzeIn, request: Request):
    """Analyse complète, identique à celle du pipeline (2 appels au LLM)."""
    extractor = request.app.state.extractor

    # Si l'appel Seniority échoue, extract_best_models lève une RuntimeError.
    # Le try ne contient que cet appel, pour ne pas masquer d'autres erreurs.
    try:
        result = extractor.extract_best_models(_to_dataframe(offer))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    # Si seul l'appel Full a échoué, l'erreur est dans la colonne `erreur`
    row = _first_row(result)

    return _clean_stacks(row)
