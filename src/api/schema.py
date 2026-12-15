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
                    "poste": "Stagiaire ingénieur IA",
                    "experience": (
                        "Votre profil : Vous préparez un diplôme d'ingénieur de niveau Bac+4 ou Bac+5, avec une spécialisation ou un intérêt marqué pour l'IA, la data ou le développement logiciel. "
                        "Vous savez développer en Python, utiliser Git et interagir avec une API. "
                        "Vous accordez de l'importance à la lisibilité du code et aux tests. "
                        "Vous avez des bases en machine learning et en traitement du langage, et vous souhaitez approfondir le fonctionnement et l'utilisation des LLM. "
                        "Vous êtes curieux des problématiques de représentation des connaissances, de structuration des données et de leur exploitation par l'IA. "
                        "Vous aimez comprendre un problème, formuler une hypothèse et la confronter aux résultats. "
                        "Vous savez expliquer votre démarche et demander de l'aide lorsque c'est nécessaire. "
                        "Les compétences appréciées : Un projet personnel, académique ou open source autour des LLM, du RAG ou des agents, avec du code ou des résultats que vous pouvez présenter. "
                        "Une première expérience avec une base vectorielle, une base de données SQL, Docker, Linux ou TypeScript. "
                        "Une connaissance ou un intérêt pour les graphes de connaissances, les ontologies, les bases de données orientées graphe ou le GraphRAG. "
                        "Une première exploration des frameworks d'agents IA, du protocole MCP, de PyTorch, du fine-tuning ou des outils d'évaluation de modèles. "
                        "Vous n'avez pas encore touché à tous ces sujets ? "
                        "Présentez-nous un projet et ce que vous avez appris en le réalisant."
                    ),
                    "description": (
                        "Vous êtes en école d’ingénieur et vous souhaitez travailler sur des applications concrètes de l’IA générative et agentique, à l’intersection des LLM, des données et des modèles métier ? "
                        "Vos missions : Développer des agents IA capables d'interroger des données, d'utiliser des outils et des API (notamment via MCP) pour répondre à des besoins métier concrets. "
                        "Contribuer à la conception et à l'exploitation de graphes de connaissances et d'ontologies métier, en modélisant les entités, leurs relations et les règles associées pour fournir un contexte structuré aux agents IA. "
                        "Construire et améliorer des pipelines RAG : préparation des documents, indexation, recherche d'informations et génération de réponses sourcées. "
                        "Expérimenter des approches de recherche hybride et de GraphRAG combinant données documentaires et relations métier. "
                        "Connecter différentes sources de données (bases de données, API, applications métier, documents) et contribuer à leur structuration et à leur mise en relation au sein d'un modèle commun. "
                        "Concevoir des jeux de test et comparer les solutions selon la qualité des réponses, leur fiabilité, le temps de réponse et le coût. "
                        "Analyser les erreurs pour proposer des améliorations mesurables. "
                        "Intégrer les composants dans une application avec des API, des tests et des journaux d'exécution, en tenant compte de la traçabilité et des droits d'accès aux données et aux actions. "
                        "Présenter vos résultats à l'équipe, documenter les choix techniques et partager une veille ciblée sur les méthodes utiles au projet."
                    ),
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
