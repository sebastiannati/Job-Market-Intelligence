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

[<img src="docs/images/logos/powerbi.png" height="16"> Consulter le tableau de bord](https://app.powerbi.com/view?r=eyJrIjoiYjdiNTQwNzQtNmM2Ny00Nzg0LWE0NmUtMjlkODkyZjVkZTFhIiwidCI6ImQyNDE1ZmFmLTk3NzMtNDJhNi1iNWJmLTczNzhkODM2MmEzYiJ9&pageName=99070c81b5b8ace035a5)

![Page « Vue d'ensemble » du tableau de bord Power BI](docs/images/dashboard_vue_ensemble.png)

**Vue d'ensemble du marché**

- **1 970 offres uniques**, réparties en **6 catégories de métiers** et publiées par **976 entreprises distinctes**.
- **LinkedIn** fournit la moitié des offres (996, soit 50,6 %), devant HelloWork (344, 17,5 %), Indeed (322, 16,3 %), France Travail (227, 11,5 %) et Station F (81, 4,1 %).
- **Consultant Data / IA** est la catégorie la plus représentée (448 offres), devant Data Analyst (366), Data Engineer (360), ML / IA Engineer (288) et Data Scientist (231). 277 offres sont classées « Autre ».
- Les entreprises les plus actives sont **Onepoint** (32 offres), **Safran** (27) et **Sia** (25). Le marché reste très fragmenté.

**Séniorité et expérience**

- Les offres **Senior** (760, 38,6 %) et **Intermédiaire** (747, 37,9 %) dominent. Les offres **Stage / Alternance** en représentent 16,2 % (319), et les offres **Junior** seulement 7,3 % (144).
- Seules **0,76 %** des offres sont des postes juniors dont l'expérience minimale identifiée est de zéro an. Une partie des offres sans exigence d'expérience identifiée peut néanmoins rester accessible aux jeunes diplômés.
- Les postes de **ML / IA Engineer** (50,3 %) et de **Consultant Data / IA** (49,6 %) sont les plus orientés vers des profils seniors. Les **Data Analysts** sont les plus ouverts aux stages et alternances (37,7 %).

**Stack technologique**

- **Python** (993 offres, environ une sur deux) et **SQL** (736) sont les technologies les plus demandées, devant Power BI (396) et les trois grands clouds : AWS (314), Google Cloud Platform (288) et Microsoft Azure (253).
- Les compétences complémentaires varient selon le métier :
  - Outils de BI et de reporting pour les **Data Analysts** (Power BI, Excel, Tableau).
  - Traitement et orchestration pour les **Data Engineers** (Spark, Airflow, dbt).
  - Bibliothèques de Machine Learning pour les **Data Scientists** (PyTorch, scikit-learn).
  - Deep Learning et conteneurisation pour les **ML / IA Engineers** (PyTorch, Docker, Kubernetes).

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

## Stack technique

| Domaine | Technologies |
|---|---|
| Extraction | Python, Playwright |
| Stockage | MongoDB Atlas, Azure Data Lake Storage Gen2 |
| Traitement | Pandas, SQL, Databricks |
| IA générative | Ollama, Qwen3 14B |
| Normalisation des entreprises | spaCy, expressions régulières, LLM |
| Évaluation | scikit-learn |
| Data Warehouse | Databricks SQL, Azure SQL |
| Visualisation | Power BI |

## Installation

### Prérequis

- **[uv](https://docs.astral.sh/uv/)** : gestionnaire de projet Python, qui installe aussi Python 3.12 si nécessaire (`brew install uv` sur macOS)
- **[Ollama](https://ollama.com/)** avec le modèle Qwen3 14B : `ollama pull qwen3:14b` (environ 9 Go, GPU recommandé)
- **Un cluster MongoDB Atlas** contenant les offres brutes (couche Bronze)
- **[Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli)**, uniquement pour l'export vers Azure Data Lake

> Les scrapers ne sont pas publiés : le pipeline démarre à partir des offres déjà stockées dans MongoDB. Un extrait des données brutes est disponible dans [`data/bronze/`](data/bronze/).

### Mise en place

```bash
git clone https://github.com/sebastiannati/Job-Market-Intelligence.git
cd Job-Market-Intelligence

uv sync              # crée .venv et installe les versions exactes de uv.lock
```

`uv sync` installe aussi le modèle spaCy `fr_core_news_md` et les outils des notebooks (groupe `dev`). Pour n'installer que le nécessaire à l'exécution du pipeline : `uv sync --no-dev`.

### Configuration

Créer un fichier `atlas-credentials.env` à la racine du projet (il est ignoré par git) :

```env
MONGODB_URI=mongodb+srv://<utilisateur>:<mot_de_passe>@<cluster>.mongodb.net/
```

Pour l'export vers Azure, s'authentifier avec `az login`. Le compte de stockage et le conteneur sont définis dans [`src/load/azuredb.py`](src/load/azuredb.py).

### Utilisation

```bash
# Exécuter le pipeline et sauvegarder la couche Silver en local
uv run python pipeline.py -o data/silver/job_offers.parquet

# Exécuter le pipeline et sauvegarder la couche Silver dans Azure Data Lake
uv run python pipeline.py -o silver/job_offers.parquet --azure

# Envoyer un fichier local existant vers Azure Data Lake, sans relancer le pipeline
uv run python pipeline.py -i data/silver/job_offers.parquet -o silver/job_offers.parquet --azure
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
- [Configuration des prompts](src/transformation/instructions_llm.json)
- [Scripts du Data Warehouse](warehouse/)