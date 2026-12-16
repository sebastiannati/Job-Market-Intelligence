# API d'analyse d'une offre

L'API, développée avec **FastAPI**, analyse n'importe quelle offre d'emploi Data & IA à partir de son texte. Elle renvoie le métier, la séniorité, l'expérience demandée et les technologies requises ou souhaitées.

Elle réutilise les prompts et la normalisation des technologies du pipeline. Elle fonctionne en local et ne nécessite **ni MongoDB ni Azure** : seuls [uv et Ollama](../README.md#prérequis) sont requis.

## Lancer l'API

Après l'[installation du projet](../README.md#mise-en-place), depuis la racine du dépôt :

```bash
uv run uvicorn src.api.main:inference_app
```

L'interface interactive est disponible sur **http://127.0.0.1:8000/docs** : ouvrir `POST /offers/analyze`, cliquer sur **Try it out**, remplir l'offre, puis cliquer sur **Execute**.

| Route | Rôle |
|---|---|
| `POST /offers/analyze` | Analyse une offre |
| `GET /health` | Vérifie qu'Ollama répond et que le modèle est installé |

## Exemple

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
