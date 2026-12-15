# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

End-to-end data pipeline analysing the Data & AI job market (Île-de-France, April 2026): scraped offers → MongoDB (Bronze) → Pandas + local LLM enrichment → Parquet on Azure Data Lake (Silver) → Databricks SQL star schema (Gold) → Azure SQL / Power BI (in progress). Code comments, docs, README and commit messages are in **French**.

## Commands

Dependencies are managed with **uv** (`pyproject.toml` + `uv.lock`, Python pinned in `.python-version`). Never use pip or edit `uv.lock` by hand.

```bash
uv sync                          # install everything (incl. dev group: ipykernel, matplotlib)
uv sync --no-dev                 # runtime only
uv add <pkg> / uv add --dev <pkg>

uv run python pipeline.py --help                          # cheap check that every import resolves
uv run python pipeline.py -o data/silver/job_offers.parquet   # full run, local Silver output
uv run python pipeline.py -o <lake/path>.parquet --azure      # full run, upload to ADLS
uv run python pipeline.py -i <local.parquet> -o <lake/path> --azure  # upload an existing file only

uv run uvicorn src.api.main:inference_app --reload        # API, interactive docs at http://127.0.0.1:8000/docs
```

There is no test suite and no linter configured.

A full run needs: `atlas-credentials.env` at the repo root (`MONGODB_URI=...`), Ollama serving `qwen3:14b`, and `az login` for `--azure`. The API only needs Ollama. **Always run from the repo root**: `src.*` imports, `mongodb.py` and the evaluation output folder in `llm.py` depend on the working directory.

## Architecture

`pipeline.py` orchestrates: `load_data()` (MongoDB load, merge `profil_recherche` into `experience`, dedupe on `poste/experience/description`, drop offers with neither description nor experience) → `LLMExtractor.extract_best_models()` (LLM) → `clean_df()` (`src/transformation/clean.py`) → `save_data()` (local Parquet or `AzureDataLake` in `src/load/azuredb.py`). Scrapers are not in the repo (gitignored); the pipeline starts from MongoDB.

### LLM prompt versioning

- All prompts live in `src/transformation/instructions_llm.json`: one entry per task (`full_extraction`, `seniority_classification`, `job_classification`, `stack_extraction`, `job_and_stack`, `company_extraction`), each with versions `v1..vN` holding `model`, `params`, `system_prompt`, JSON `schema`, plus an `active_version` key.
- `LLMExtractor` (`src/transformation/llm.py`) maps a `mode` (`Full`, `Seniority`, `Job`, `Stack`, `Job_Stack`, `Company`) to a task and calls Ollama row by row. `extract_entities(mode, df)` is the only inference entry point: a single offer is a one-row DataFrame. A failed row does not raise, its message goes into an `erreur` column.
- Inference must not write to `self`: the API shares one `LLMExtractor` instance between concurrent requests.
- **`active_version` selects the production prompt** for both the pipeline and the API. `extract_best_models()` (in `llm.py`) combines `Full` (job + stack, currently v5) and `Seniority` (currently v2). Changing `active_version` means updating the results tables in `README.md` / `docs/llm_evaluation.md`. To try a version without changing production, pass `version="vN"` explicitly.
- The annotated sets `src/transformation/data_llm/data_val.xlsx` and `data_test.xlsx` are loaded lazily (`X_val` / `X_test` properties), so they are only needed for evaluation.
- Evaluation (`evaluate_prompt`, `evaluate_prompt_versions`) writes predictions Parquet and `results_*.csv` into `src/transformation/evaluation_llm/{val,test}/`; `Performances_analysis.ipynb` reads those files to compare versions. Prompts were tuned on `val`; `test` is the held-out set.

### API (`src/api/`)

FastAPI app that analyses one offer at a time with the same prompts as the pipeline.

- `main.py` creates `inference_app` and a single `LLMExtractor` in the lifespan (`app.state.extractor`). `endpoints/health.py` serves `GET /health`, `endpoints/offers.py` serves `POST /offers/analyze`.
- `schema.py` holds the Pydantic schemas. Input rules are declared per class with `required_all` / `required_any`; empty fields become `"not provided"`, as in the pipeline.
- `/offers/analyze` calls `extract_best_models()`, turns LLM failures (`RuntimeError` or `erreur` column) into HTTP 503, then applies `to_set` + `clean_stack`. It does not call `clean_df()`, so it returns the LLM column names, not the Silver ones.
- Routes are `def`, not `async def`, because `ollama.chat` is blocking.

### Cleaning and company normalisation

`clean_df()` normalises the LLM stacks (`clean_stack` + `src/transformation/config/tech_constants.py`), buckets `experience_min`, then `standardize_companies()` normalises company names in stages: a regex/accent-insensitive key, then spaCy `fr_core_news_md` NER as a filter to decide which names are hard enough to send to the LLM (`company_extraction`). Fuzzy matching and NER alone were tried and rejected (see `docs/data_transformation.md`). `src/transformation/extraction_regex.py` holds the regex pre-classification of job titles and seniority.

### Silver → Gold contract

At the end, `clean_df()` drops the LLM-analysis columns and renames everything to English Silver column names (`job_title`, `job_category`, `experience_category`, `platform_name`, `scraping_month`…). These names are consumed by `warehouse/`, so renaming a column breaks the Gold layer.

- `warehouse/databricks/`: runs **on Databricks, not locally** (PySpark is not a project dependency). `notebooks/build_gold.py` reads Silver from `abfss://joboffers@jobmarketstorage...` and executes the numbered SQL files in `sql/` in order (create dims/fact/bridge, then load).
- `warehouse/azure_sql/`: T-SQL DDL for the same model in Azure SQL. It is kept separate from the Databricks SQL because the dialects differ. Don't add explicit transactions to the Databricks SQL files: `spark.sql` rejects them.
- The model is a star schema with a fact table and an offer↔technology bridge table (`docs/architecture.md`).

## Conventions

- Commit messages are in French. When Claude did a meaningful part of the work, describe its role in one sentence in the commit body, written from the user's point of view.
- `Co-Authored-By: Claude` trailer: add it only to commits that touch documentation alone (`README.md`, `docs/`, `CLAUDE.md`). Never add it to commits that change code.
- Errors are raised as `raise RuntimeError(...) from e`, never `raise("...")`.
