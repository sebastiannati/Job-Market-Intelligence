# Job Market Intelligence

**Quels métiers, quels niveaux d'expérience et quelles technologies recherchent les recruteurs Data & IA en Île-de-France ?**

Pour y répondre, ce projet personnel transforme **2 472 annonces** issues de 5 plateformes en un tableau de bord Power BI. Le pipeline couvre toute la chaîne : collecte, enrichissement par un LLM local, modélisation en étoile et visualisation.

**[<img src="docs/images/logos/powerbi.png" height="16"> Ouvrir le tableau de bord interactif](https://app.powerbi.com/view?r=eyJrIjoiYjdiNTQwNzQtNmM2Ny00Nzg0LWE0NmUtMjlkODkyZjVkZTFhIiwidCI6ImQyNDE1ZmFmLTk3NzMtNDJhNi1iNWJmLTczNzhkODM2MmEzYiJ9&pageName=99070c81b5b8ace035a5)**

[![Page « Vue d'ensemble » du tableau de bord Power BI](docs/images/dashboard_vue_ensemble.png)](https://app.powerbi.com/view?r=eyJrIjoiYjdiNTQwNzQtNmM2Ny00Nzg0LWE0NmUtMjlkODkyZjVkZTFhIiwidCI6ImQyNDE1ZmFmLTk3NzMtNDJhNi1iNWJmLTczNzhkODM2MmEzYiJ9&pageName=99070c81b5b8ace035a5)

## Ce que montrent les données

Sur les **1 970 offres** conservées après nettoyage, publiées par 976 entreprises :

- **Peu d'offres pour les juniors.** Elles représentent 7,3 % du total, contre 76,5 % pour les niveaux Intermédiaire et Senior. Les stages et alternances comptent pour 16,2 %.
- **Python et SQL forment le socle commun.** Python est cité dans la moitié des offres, SQL dans 37 %.
- **Le reste de la stack dépend du métier.** Power BI apparaît dans 57 % des offres de Data Analyst, Spark dans 29 % des offres de Data Engineer et PyTorch dans 30 % des offres de ML / IA Engineer.
- **Le conseil arrive en tête.** Consultant Data / IA est le métier le plus représenté, avec 448 offres.

> Périmètre : offres collectées en avril 2026 en Île-de-France, dont la moitié sur LinkedIn. Le métier, la séniorité et les technologies sont prédits par un LLM, avec les [marges d'erreur décrites plus bas](#fiabilité-du-llm).

## Architecture

![Architecture du pipeline](docs/images/pipeline_illustration.png)

| Étape | Outils | Rôle |
|---|---|---|
| Collecte | Python, Playwright | Extraire les offres de LinkedIn, Indeed, France Travail, HelloWork et Station F |
| Bronze | MongoDB Atlas | Stocker les offres brutes |
| Enrichissement | Pandas, Qwen3 14B (Ollama), spaCy | Dédupliquer, classer les offres, extraire les technologies et normaliser les entreprises |
| Silver | Azure Data Lake Storage Gen2 | Stocker les offres préparées au format Parquet |
| Gold | Databricks SQL, Azure SQL | Construire le schéma en étoile, puis le servir à Power BI |
| Visualisation | Power BI | Explorer les résultats |

Une **API FastAPI** permet aussi d'analyser une offre à la demande avec les mêmes prompts.

### Choix techniques

- **Un LLM local :** les offres sont du texte libre, difficile à classer avec des règles. Qwen3 14B s'exécute en local, sans coût d'API.
- **Deux appels par offre :** le premier extrait le métier et les technologies, le second la séniorité, mieux classée par un prompt dédié.
- **Un LLM seulement si nécessaire pour les entreprises :** des expressions régulières nettoient les noms, puis spaCy repère les cas ambigus, seuls transmis au LLM.
- **Une table de pont pour les technologies :** une offre en cite plusieurs, chacune étant requise ou souhaitée.
- **Une stack cloud volontairement complète :** ce volume de données ne l'exige pas. L'objectif était aussi de pratiquer une architecture médaillon de bout en bout.

## Fiabilité du LLM

J'ai comparé plusieurs versions de prompts à des offres annotées : préannotation par des LLM, puis revue et correction manuelles. Voici les scores des versions retenues sur les 39 offres de test :

| Tâche | Métrique | Score |
|---|---|---:|
| Métier | Macro-F1 | **89,9 %** |
| Séniorité | Macro-F1 | **86,5 %** ⚠️ |
| Technologies | F1 micro | **81,6 %** |
| Nom d'entreprise | Accuracy (35 noms) | **100 %** |

⚠️ **Le score de séniorité est probablement optimiste.** Le prompt retenu est le meilleur sur le test, mais n'obtient que 70,4 % en validation, où une autre version atteint 86,3 %. Un nouveau jeu de test indépendant est nécessaire pour trancher.

Sur un échantillon de cette taille, une seule erreur représente environ 2,6 points d'accuracy. La méthode, les résultats par version et les limites sont détaillés dans [Évaluation du LLM](docs/llm_evaluation.md).

## Démarrage rapide : analyser une offre

L'API fonctionne en local, **sans MongoDB ni Azure**.

### Prérequis

- **[uv](https://docs.astral.sh/uv/)**, qui gère les dépendances et installe Python 3.12 si nécessaire
- **[Ollama](https://ollama.com/)** (modèle d'environ 9 Go, GPU recommandé)

### Mise en place

```bash
git clone https://github.com/sebastiannati/Job-Market-Intelligence.git
cd Job-Market-Intelligence

uv sync
ollama pull qwen3:14b
uv run uvicorn src.api.main:inference_app
```

Ouvrir ensuite **http://127.0.0.1:8000/docs** : la route `POST /offers/analyze` est préremplie avec un exemple. Extrait de la réponse pour cette offre de stage :

```json
{
  "job_predicted": "ML / IA Engineer",
  "seniority_llm": "Stage/Alternance",
  "stack_required": ["Git", "Python"]
}
```

L'exemple complet et les règles de saisie sont dans la [documentation de l'API](docs/api.md).

## Installation du pipeline complet

<details>
<summary>Configuration et commandes (MongoDB et Azure)</summary>

<br>

En plus des prérequis ci-dessus :

- **Un cluster MongoDB Atlas** contenant les offres brutes
- **[Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli)**, uniquement pour l'export vers Azure Data Lake

Les scrapers ne sont pas publiés : le pipeline démarre à partir des offres déjà stockées dans MongoDB. Un extrait des données brutes est disponible dans [`data/bronze/`](data/bronze/).

**1. Configurer les accès**

Créer un fichier `atlas-credentials.env` à la racine du projet (il est ignoré par git) :

```env
MONGODB_URI=mongodb+srv://<utilisateur>:<mot_de_passe>@<cluster>.mongodb.net/
```

Pour Azure, s'authentifier avec `az login`. Le compte de stockage et le conteneur sont définis dans [`src/load/azuredb.py`](src/load/azuredb.py).

**2. Lancer le pipeline**

```bash
# Sauvegarder la couche Silver en local
uv run python pipeline.py -o data/silver/job_offers.parquet

# Sauvegarder la couche Silver dans Azure Data Lake
uv run python pipeline.py -o 2026/Avril/job_offers.parquet --azure

# Envoyer un fichier existant vers Azure, sans relancer le pipeline
uv run python pipeline.py -i data/silver/job_offers.parquet -o 2026/Avril/job_offers.parquet --azure
```

Le chemin Azure doit respecter le format `<année>/<Mois>/job_offers.parquet`, avec le mois en toutes lettres, car le notebook Databricks lit ce chemin.

**3. Construire la couche Gold**

Le notebook [`build_gold.py`](warehouse/databricks/notebooks/build_gold.py) s'exécute sur Databricks. Voir [Architecture et modèle dimensionnel](docs/architecture.md).

</details>

## Limites et prochaines étapes

Le pipeline a traité un seul mois de données et se lance manuellement. Les prochaines étapes :

1. **Consolider l'évaluation** avec un jeu de test indépendant et plus grand.
2. **Ajouter des tests automatisés** sur les fonctions de nettoyage.
3. **Rendre le chargement Azure SQL incrémental**, pour suivre le marché mois par mois.
4. **Orchestrer le cycle complet**, de la collecte à l'actualisation de Power BI.

## Documentation

| Document | Contenu |
|---|---|
| [Transformation des données](docs/data_transformation.md) | Nettoyage, enrichissement et approches expérimentées |
| [Évaluation du LLM](docs/llm_evaluation.md) | Jeux annotés, métriques et choix des prompts |
| [Architecture et modèle dimensionnel](docs/architecture.md) | Schéma en étoile, table de pont et chargement |
| [API](docs/api.md) | Routes, règles de saisie et exemple complet |

Côté code : [pipeline](pipeline.py) · [transformations et LLM](src/transformation/) · [prompts](src/transformation/instructions_llm.json) · [API](src/api/) · [entrepôt de données](warehouse/)
