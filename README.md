# Job Market Intelligence

**Analyse du marché de l'emploi Data & IA en France.**

Ce projet personnel consiste à développer un pipeline Data de bout en bout pour collecter, nettoyer, classifier et analyser des offres d'emploi.

L'objectif est de transformer des données non structurées en informations exploitables dans **Power BI**, afin d'étudier les métiers, les niveaux d'expérience et les compétences techniques recherchées.

La collecte initiale porte sur **avril 2026**, avec un ciblage géographique de l'Île-de-France. Les résultats ne représentent donc pas l'ensemble du marché français.

## Architecture

Le projet repose sur une **architecture médaillon** :

1. **Collecte — Python et Playwright :** extraction des offres depuis plusieurs plateformes.
2. **MongoDB Atlas — Bronze :** stockage des offres brutes.
3. **Python et LLM local :** nettoyage, classification et extraction d'informations avec Qwen3 14B.
4. **Azure Data Lake Storage Gen2 — Silver :** stockage des données préparées au format Parquet.
5. **Databricks SQL — Silver → Gold :** création et alimentation du modèle dimensionnel.
6. **Azure SQL — Gold :** stockage du Data Warehouse, alimenté depuis Databricks.
7. **Power BI :** analyse et visualisation dans un tableau de bord publié.

![Architecture du pipeline](docs/images/pipeline_illustration.png)

En complément du pipeline, une **API FastAPI** permet d'[analyser une offre à la demande](#tester-une-offre-avec-lapi) avec le même modèle et les mêmes prompts.

Les choix de modélisation sont détaillés dans [Architecture et modèle dimensionnel](docs/architecture.md).

## Préparation et enrichissement

Les offres proviennent de **LinkedIn, Indeed, France Travail, Station F et HelloWork**.

Après leur chargement depuis MongoDB, les données sont harmonisées et dédupliquées avec Pandas. Le LLM identifie ensuite le métier, la séniorité et les technologies requises ou souhaitées.

Les résultats sont normalisés avant leur export vers la couche Silver.

Voir [Transformation et enrichissement des données](docs/data_transformation.md) pour les règles appliquées et les approches expérimentées.

## Résultats

- **2 472 offres** collectées.
- **1 970 offres** conservées après nettoyage et déduplication.
- **Modèle dimensionnel :** dimensions, table de faits et table de pont des technologies, construit avec Databricks SQL puis copié dans Azure SQL.
- **Tableau de bord Power BI :** couverture, méthodologie, vue d'ensemble, séniorité et expérience, stack technologique et perspectives.

### Tableau de bord Power BI

![Page « Vue d'ensemble » du tableau de bord Power BI](docs/images/dashboard_vue_ensemble.png)

- **Vue d'ensemble :** 1 970 offres publiées par 976 entreprises, dont la moitié sur LinkedIn. **Consultant Data / IA** est le métier le plus représenté (448 offres).
- **Séniorité et expérience :** les postes **Senior** (38,6 %) et **Intermédiaire** (37,9 %) dominent, contre **7,3 %** de postes Junior.
- **Stack technologique :** **Python** (993 offres) et **SQL** (736) sont les plus demandés, complétés par des outils propres à chaque métier : BI pour les Data Analysts, Spark et Airflow pour les Data Engineers.

👉 **[<img src="docs/images/logos/powerbi.png" height="16"> Consultez le tableau de bord interactif](https://app.powerbi.com/view?r=eyJrIjoiYjdiNTQwNzQtNmM2Ny00Nzg0LWE0NmUtMjlkODkyZjVkZTFhIiwidCI6ImQyNDE1ZmFmLTk3NzMtNDJhNi1iNWJmLTczNzhkODM2MmEzYiJ9&pageName=99070c81b5b8ace035a5)** pour explorer les résultats en détail et filtrer les technologies par niveau de séniorité.

### Évaluation du LLM

Les versions de prompts utilisant **Qwen3 14B** sont comparées à des annotations de référence préannotées par des LLM, puis revues et corrigées manuellement.

| Tâche | Configuration retenue | Résultat sur le test |
|---|---|---:|
| Classification du métier | `Full v5` | Macro-F1 : **89,9 %** |
| Classification de la séniorité | `Seniority v2` | Macro-F1 : **86,5 %** |
| Extraction des technologies | `Full v5` | F1 micro global : **81,6 %** |
| Normalisation des entreprises | `Company v1` | Accuracy : **100 %** sur 35 noms renseignés |

Pour l'extraction des technologies, le prompt spécialisé `Stack v2` obtient un F1 global légèrement supérieur (**82,3 %**). `Full v5` est retenu car il extrait le métier et les technologies en un seul appel au modèle.

Les trois premières tâches sont évaluées sur **39 offres de test**. Ces résultats restent à interpréter au regard de la taille des échantillons et de la démarche de sélection des prompts.

Voir [Évaluation des prompts du LLM](docs/llm_evaluation.md) pour les jeux utilisés, les graphiques et les limites méthodologiques.

## Tester une offre avec l'API

L'API, développée avec **FastAPI**, analyse n'importe quelle offre d'emploi Data & IA à partir de son texte. Elle renvoie le métier, la séniorité, l'expérience demandée et les technologies requises ou souhaitées.

Elle réutilise les prompts et la normalisation des technologies du pipeline. Elle fonctionne en local et ne nécessite **ni MongoDB ni Azure** : seuls [uv et Ollama](#prérequis) sont requis.

### Lancer l'API

Après l'[installation du projet](#mise-en-place), depuis la racine du dépôt :

```bash
uv run uvicorn src.api.main:inference_app
```

L'interface interactive est disponible sur **http://127.0.0.1:8000/docs** : ouvrir `POST /offers/analyze`, cliquer sur **Try it out**, remplir l'offre, puis cliquer sur **Execute**.

| Route | Rôle |
|---|---|
| `POST /offers/analyze` | Analyse une offre |
| `GET /health` | Vérifie qu'Ollama répond et que le modèle est installé |

### Exemple

Offre de stage en ingénierie IA :

```bash
curl -X POST http://127.0.0.1:8000/offers/analyze \
  -H "Content-Type: application/json" \
  -d @- <<'EOF'
{
  "poste": "Stagiaire ingénieur IA",
  "experience": "Votre profil : Vous préparez un diplôme d'ingénieur de niveau Bac+4 ou Bac+5, avec une spécialisation ou un intérêt marqué pour l'IA, la data ou le développement logiciel. Vous savez développer en Python, utiliser Git et interagir avec une API. Vous accordez de l'importance à la lisibilité du code et aux tests. Vous avez des bases en machine learning et en traitement du langage, et vous souhaitez approfondir le fonctionnement et l'utilisation des LLM. Vous êtes curieux des problématiques de représentation des connaissances, de structuration des données et de leur exploitation par l'IA. Vous aimez comprendre un problème, formuler une hypothèse et la confronter aux résultats. Vous savez expliquer votre démarche et demander de l'aide lorsque c'est nécessaire. Les compétences appréciées : Un projet personnel, académique ou open source autour des LLM, du RAG ou des agents, avec du code ou des résultats que vous pouvez présenter. Une première expérience avec une base vectorielle, une base de données SQL, Docker, Linux ou TypeScript. Une connaissance ou un intérêt pour les graphes de connaissances, les ontologies, les bases de données orientées graphe ou le GraphRAG. Une première exploration des frameworks d'agents IA, du protocole MCP, de PyTorch, du fine-tuning ou des outils d'évaluation de modèles. Vous n'avez pas encore touché à tous ces sujets ? Présentez-nous un projet et ce que vous avez appris en le réalisant.",
  "description": "Vous êtes en école d’ingénieur et vous souhaitez travailler sur des applications concrètes de l’IA générative et agentique, à l’intersection des LLM, des données et des modèles métier ? Vos missions : Développer des agents IA capables d'interroger des données, d'utiliser des outils et des API (notamment via MCP) pour répondre à des besoins métier concrets. Contribuer à la conception et à l'exploitation de graphes de connaissances et d'ontologies métier, en modélisant les entités, leurs relations et les règles associées pour fournir un contexte structuré aux agents IA. Construire et améliorer des pipelines RAG : préparation des documents, indexation, recherche d'informations et génération de réponses sourcées. Expérimenter des approches de recherche hybride et de GraphRAG combinant données documentaires et relations métier. Connecter différentes sources de données (bases de données, API, applications métier, documents) et contribuer à leur structuration et à leur mise en relation au sein d'un modèle commun. Concevoir des jeux de test et comparer les solutions selon la qualité des réponses, leur fiabilité, le temps de réponse et le coût. Analyser les erreurs pour proposer des améliorations mesurables. Intégrer les composants dans une application avec des API, des tests et des journaux d'exécution, en tenant compte de la traçabilité et des droits d'accès aux données et aux actions. Présenter vos résultats à l'équipe, documenter les choix techniques et partager une veille ciblée sur les méthodes utiles au projet."
}
EOF
```

Réponse de l'API :

```json
{
  "job_predicted": "ML / IA Engineer",
  "reason_job": "Le cœur du poste est la conception et l'intégration d'agents IA, la mise en œuvre de pipelines RAG, l'expérimentation avec des graphes de connaissances et la connexion de sources de données, ce qui correspond au métier de ML / IA Engineer.",
  "seniority_llm": "Stage/Alternance",
  "is_internship": true,
  "experience_min": null,
  "experience_max": null,
  "experience_type": "unknown",
  "stack_required": ["Git", "Python"],
  "stack_desired": ["Base de données sql", "Base vectorielle", "Bases de données orientées graphe", "Docker", "Frameworks d'agents ia", "Graphes de connaissances", "Graphrag", "Linux", "Ontologies", "Outils d'évaluation de modèles", "Protocole mcp", "PyTorch", "TypeScript"]
}
```

Les technologies connues sont normalisées, mais quelques termes généraux extraits par le LLM peuvent subsister (ici « Base vectorielle »). La réponse peut légèrement varier d'un appel à l'autre.

Le champ `poste` est obligatoire, ainsi qu'au moins un des champs `experience` et `description`.

> Dans `/docs`, chaque champ doit tenir sur une seule ligne : le format JSON n'accepte pas les retours à la ligne dans un texte. Les remplacer par des espaces ou par `\n`.

## Stack technique

| Domaine | Technologies |
|---|---|
| Extraction | Python, Playwright |
| Stockage | MongoDB Atlas, Azure Data Lake Storage Gen2 |
| Traitement | Pandas, SQL, Databricks |
| IA générative | Ollama, Qwen3 14B |
| API | FastAPI, Pydantic |
| Normalisation des entreprises | spaCy, expressions régulières, LLM |
| Évaluation | scikit-learn |
| Data Warehouse | Databricks SQL, Azure SQL |
| Visualisation | Power BI |

## Installation

### Prérequis

- **[uv](https://docs.astral.sh/uv/)** : gestionnaire de projet Python, qui installe aussi Python 3.12 si nécessaire (`brew install uv` sur macOS)
- **[Ollama](https://ollama.com/)** avec le modèle Qwen3 14B : `ollama pull qwen3:14b` (environ 9 Go, GPU recommandé)
- **Un cluster MongoDB Atlas** contenant les offres brutes (couche Bronze), uniquement pour le pipeline
- **[Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli)**, uniquement pour l'export vers Azure Data Lake

> Les scrapers ne sont pas publiés : le pipeline démarre à partir des offres déjà stockées dans MongoDB. Un extrait des données brutes est disponible dans [`data/bronze/`](data/bronze/).

### Mise en place

```bash
git clone https://github.com/sebastiannati/Job-Market-Intelligence.git
cd Job-Market-Intelligence

uv sync              # crée .venv et installe les versions exactes de uv.lock
```

`uv sync` installe aussi le modèle spaCy `fr_core_news_md` et les outils des notebooks (groupe `dev`). Pour n'installer que le nécessaire à l'exécution du pipeline : `uv sync --no-dev`.

### Configuration du pipeline

Créer un fichier `atlas-credentials.env` à la racine du projet (il est ignoré par git) :

```env
MONGODB_URI=mongodb+srv://<utilisateur>:<mot_de_passe>@<cluster>.mongodb.net/
```

Pour l'export vers Azure, s'authentifier avec `az login`. Le compte de stockage et le conteneur sont définis dans [`src/load/azuredb.py`](src/load/azuredb.py). Le notebook Databricks lit le fichier `<année>/<Mois>/job_offers.parquet` de ce conteneur, avec le mois en toutes lettres (par exemple `2026/Avril/job_offers.parquet`) : le chemin de sortie Azure doit respecter ce format.

### Utilisation du pipeline

```bash
# Exécuter le pipeline et sauvegarder la couche Silver en local
uv run python pipeline.py -o data/silver/job_offers.parquet

# Exécuter le pipeline et sauvegarder la couche Silver dans Azure Data Lake
uv run python pipeline.py -o 2026/Avril/job_offers.parquet --azure

# Envoyer un fichier local existant vers Azure Data Lake, sans relancer le pipeline
uv run python pipeline.py -i data/silver/job_offers.parquet -o 2026/Avril/job_offers.parquet --azure
```

`uv run` exécute la commande dans l'environnement du projet, sans avoir à l'activer.

## Automatisation prévue

L'objectif est d'automatiser le cycle complet :

1. Lancement planifié des scrapers.
2. Ingestion des observations dans MongoDB.
3. Nettoyage, inférence locale et normalisation.
4. Export des données Silver dans Azure Data Lake.
5. Alimentation du modèle Gold.
6. Actualisation du modèle sémantique Power BI après validation du chargement.

L'orchestration devra gérer les dépendances, les journaux d'exécution, les alertes et la reprise sans duplication.

L'inférence locale nécessitera que la machine hébergeant Ollama soit disponible. L'outil d'orchestration reste à sélectionner.

**Statut : automatisation prévue, non encore implémentée.**

## Autres perspectives

- Étendre les collectes à de nouvelles périodes et zones géographiques.
- Développer un assistant RAG de candidature, alimenté par mon parcours, mes expériences et mes projets.

## Documentation technique

| Document | Contenu |
|---|---|
| [Transformation des données](docs/data_transformation.md) | Nettoyage, inférence, normalisation et approches expérimentées |
| [Évaluation du LLM](docs/llm_evaluation.md) | Jeux annotés, métriques, graphiques et choix des prompts |
| [Architecture et modèle dimensionnel](docs/architecture.md) | Schéma étoile, table de faits, table de pont et alimentation |

### Code source

- [Pipeline principal](pipeline.py)
- [Chargement et stockage](src/load/)
- [Transformations et inférence](src/transformation/)
- [API d'analyse d'une offre](src/api/)
- [Configuration des prompts](src/transformation/instructions_llm.json)
- [Scripts du Data Warehouse](warehouse/)