"""
Schémas de l'API : ce que le client a le droit d'envoyer (*In) et ce qu'il reçoit (*Out).

Place dans l'API :
    JSON du client -> *In (validation) -> route (offers.py) -> LLMExtractor -> *Out -> JSON

FastAPI lit ces classes tout seul : il refuse les requêtes invalides (erreur 422) avant
d'exécuter la route, et s'en sert pour générer la page /docs.
"""

from typing import ClassVar

from pydantic import BaseModel, field_validator, model_validator

# Même valeur que le `fillna` de LLMExtractor.extract_entities :
# le LLM reçoit donc le même texte via l'API que via le pipeline.
NOT_PROVIDED = "not provided"


# ---------------------------------------------------------------- Entrées

class OfferIn(BaseModel):
    """Base commune : les champs d'une offre et leur validation.

    Elle n'est utilisée directement par aucune route. Chaque tâche a sa sous-classe, qui
    change seulement `required_all` et `required_any`, pour ne pas réécrire les champs et les validateurs.
    """

    # required_all : tous ces champs doivent être remplis (« et »).
    # required_any : au moins un de ces champs doit être rempli (« ou »).
    # ClassVar : ce sont des règles internes, pas des champs que le client peut envoyer.
    required_all: ClassVar[tuple[str, ...]] = ()
    required_any: ClassVar[tuple[str, ...]] = ("poste", "experience", "description")

    # Mêmes noms que les colonnes lues par LLMExtractor : l'offre devient
    # directement une ligne de DataFrame, sans renommage.
    poste: str | None = NOT_PROVIDED
    experience: str | None = NOT_PROVIDED
    description: str | None = NOT_PROVIDED

    # Offre d'exemple qui préremplit le formulaire de /docs
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "poste": "Data Engineer H/F",
                    "experience": "3 ans minimum sur un poste similaire",
                    "description": "Vous construirez des pipelines Spark sur Azure Databricks...",
                }
            ]
        }
    }

    # 1re validation, champ par champ : null, "" et "   " deviennent "not provided".
    # mode="before" : s'exécute avant que Pydantic ne vérifie le type.
    @field_validator("poste", "experience", "description", mode="before")
    @classmethod
    def empty_to_not_provided(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return NOT_PROVIDED
        return value

    # 2e validation, sur l'offre entière : mode="after" car il faut comparer plusieurs
    # champs déjà nettoyés. Un ValueError ici devient une erreur 422 pour le client.
    @model_validator(mode="after")
    def check_required_fields(self):
        # Sans ces informations, le LLM inventerait une réponse
        missing = [field for field in self.required_all if getattr(self, field) == NOT_PROVIDED]
        if missing:
            raise ValueError(f"Champs obligatoires manquants : {', '.join(missing)}.")

        if all(getattr(self, field) == NOT_PROVIDED for field in self.required_any):
            raise ValueError(f"Il faut au moins un champ parmi : {', '.join(self.required_any)}.")
        return self


class JobStackIn(OfferIn):
    """Entrée de /offers/job-stack : poste ET (expérience OU description).

    Le titre sert à trouver le métier, l'expérience ou la description à trouver les technologies.
    """

    required_all = ("poste",)
    required_any = ("experience", "description")


class SeniorityIn(OfferIn):
    """Entrée de /offers/seniority. Un titre seul peut suffire (ex. : « Data Engineer Senior »)."""

    required_any = ("poste", "experience", "description")


class AnalyzeIn(OfferIn):
    """Entrée de /offers/analyze : poste ET (expérience OU description), comme /offers/job-stack.

    Un peu plus strict que `load_data()` du pipeline, qui accepte une offre sans poste.
    """

    required_all = ("poste",)
    required_any = ("experience", "description")


# ---------------------------------------------------------------- Sorties
# Les routes renvoient toute la ligne du DataFrame ; ces classes filtrent ce que le client
# voit. Les colonnes internes (level_title, level_description...) sont retirées.

class JobStackOut(BaseModel):
    """Full renvoie aussi une séniorité, absente ici : la version retenue vient de Seniority."""

    job_predicted: str
    reason_job: str | None = None
    stack_required: list[str] = []
    stack_desired: list[str] = []


class SeniorityOut(BaseModel):
    seniority_llm: str | None = None
    is_internship: bool | None = None
    reason_seniority: str | None = None


class OfferOut(BaseModel):
    """Analyse complète : sous-ensemble des colonnes de `extract_best_models`."""

    job_predicted: str
    reason_job: str | None = None
    seniority_llm: str | None = None
    is_internship: bool | None = None
    experience_min: float | None = None
    experience_max: float | None = None
    experience_type: str | None = None
    stack_required: list[str] = []
    stack_desired: list[str] = []
