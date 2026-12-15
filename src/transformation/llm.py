import json

import ollama
import pandas as pd
from pathlib import Path
from sklearn.metrics import accuracy_score, f1_score
from tqdm import tqdm

from src.transformation.clean import clean_stack, to_set
from src.transformation.config.job_constants import *

""" 
Ce fichier contient la classe qui permet d'extraire des informations via un model local.
"""
class LLMExtractor:
    """Regroupe tout ce que fait le LLM : inférence sur une offre, inférence par batch et évaluation des prompts.

    L'inférence ne modifie pas l'état de l'instance : une même instance peut être partagée
    entre plusieurs requêtes (API) sans que les prompts se mélangent.
    """

    # Constantes de classe (partagées par toutes les instances, accessibles via self.)
    # Mode -> tâche dans `instructions_llm.json`
    MODES = {
        "Job_Stack": "job_and_stack",
        "Seniority": "seniority_classification",
        "Job": "job_classification",
        "Stack": "stack_extraction",
        "Full": "full_extraction",
        "Company": "company_extraction",
    }

    BASE_DIR = Path(__file__).parent

    def __init__(self):
        """Charge les prompts. Les jeux d'évaluation ne sont chargés qu'au premier besoin."""
        self.instructions = self._load_prompt_configs()

        # Data for evaluation (chargées à la demande, voir X_val / X_test)
        self._X_val = None
        self._X_test = None

    def _load_prompt_configs(self):
        """Charge toutes les configurations du fichiers `instructions_llm.json` pour manipuler les versions plus facilement.

        Returns:
            dict: Dictionnaire qui contient toutes les version de chaque instructions 
            (full, seniority, job, stack) pour extraire les informations des offres d'emplois.
        """
        with open(self.BASE_DIR / "instructions_llm.json", encoding="utf-8") as f:
            return json.load(f)

    @property
    def X_val(self) -> pd.DataFrame:
        if self._X_val is None:
            self._X_val = pd.read_excel(self.BASE_DIR / "data_llm/data_val.xlsx").reset_index(drop=True)
        return self._X_val

    @property
    def X_test(self) -> pd.DataFrame:
        if self._X_test is None:
            self._X_test = pd.read_excel(self.BASE_DIR / "data_llm/data_test.xlsx").reset_index(drop=True)
        return self._X_test

    def _get_task(self, mode: str) -> str:
        if mode not in self.MODES:
            raise ValueError(f"Mode inconnu : {mode}")
        return self.MODES[mode]

    def _get_config(self, task: str, version: str = "active_version") -> tuple[str, dict]:
        """Renvoie la version résolue et sa configuration (model, params, system_prompt, schema)."""

        if task not in self.instructions:
            raise ValueError(f"Entité inconnue : {task}")

        entity = self.instructions[task]
        version = entity["active_version"] if version == "active_version" else version

        if version not in entity:
            raise ValueError(f"Version inconnue pour {task} : {version}")

        return version, entity[version]

    def _build_user_prompt(self, task: str, row: pd.Series) -> str:
        """Met une offre en texte pour le LLM (le user prompt) ; l'instruction est le system prompt."""

        if task == "company_extraction":
            return f"Company name: {row['company_normalized']}"

        return (
            f"Title: {row['poste']}\n"
            f"Raw experience: {row['experience']}\n"
            f"Description:\n{row['description']}"
        )

    def _call_llm(self, config: dict, user_prompt: str) -> tuple[dict, int]:
        """Envoie l'instruction (system prompt) et l'offre (user prompt) au LLM.

        Returns:
            tuple[dict, int]: le JSON extrait et le nombre total de tokens consommés.
        """
        response = ollama.chat(
            model=config["model"],
            messages=[
                {"role": "system", "content": config["system_prompt"]},
                {"role": "user", "content": user_prompt},
            ],
            format=config["schema"],
            options=config["params"],
            think=False,
            keep_alive="30m",
        )

        tokens = (response.prompt_eval_count or 0) + (response.eval_count or 0)

        return json.loads(response.message.content), tokens

    def extract_entities(self,mode: str,data:pd.DataFrame, version = "active_version"):
        """Applique le prompt du mode choisi à chaque offre du DataFrame.

        Une seule offre se traite comme un DataFrame d'une ligne. Une offre en échec
        n'interrompt pas les autres : l'erreur est stockée dans la colonne `erreur`.
        """

        task = self._get_task(mode)
        version, config = self._get_config(task, version)

        data = data.copy()
        
        if mode != "Company":
            colonnes = ["poste", "experience", "description"]
            data[colonnes] = data[colonnes].fillna("not provided")

        return self._predict_dataframe(task, config, data)
            
    def _predict_dataframe(self, task: str, config: dict, data: pd.DataFrame):
        """Parcourt les offres et infère avec la configuration donnée."""
        
        results = []
        total_tokens = []

        for _, row in tqdm(data.iterrows(), total=len(data)):

            try:
                res_data, tokens = self._call_llm(config, self._build_user_prompt(task, row))
                total_tokens.append(tokens)

            except Exception as error:
                res_data = {"erreur": str(error)}

            results.append(res_data)

        print("Max tokens :", max(total_tokens, default=0))
        
        df = pd.concat([data.reset_index(drop=True), pd.DataFrame(results)],axis=1)
        
        return df

    def _seniority_from_levels(self, df: pd.DataFrame) -> pd.Series:
        """Calcule la séniorité maximale à partir des trois niveaux prédits pour les prompts v1 à v3 de classification de séniorité"""

        seniority_order = {
            "Stage/Alternance": 0,
            "Junior": 1,
            "Intermédiaire": 2,
            "Senior": 3,
        }

        columns = ["level_title", "level_experience", "level_description"]

        return df[columns].apply(
            lambda row: max(
                (level for level in row if level in seniority_order),
                key=seniority_order.get,
                default=None
            ),
            axis=1
        )

    def _eval_stack(self,y_true, y_pred):
        """Calcule les métriques micro sur toutes les technologies."""

        tp = fn = fp = 0

        for true, pred in zip(y_true, y_pred):
            tp += len(true & pred) # len des bonnes extractions
            fp += len(pred - true) # len des extractions en trop
            fn += len(true - pred) # len des extractions en moins

        precision = tp/(tp+fp) # mesures les techno en trop (si fp (techno en trop) petit alors fp/fp =1)
        recall = tp/(fn+tp)  # mesures les techno en moins (si fn petit (techno qui manquent) alors tp/tp)
        f1 = 2*(precision*recall)/(precision+recall)#moyenne harmonique des deux

        return {
            "precision": precision,
            "recall": recall,
            "f1": f1
        }

    def evaluate_prompt(self, mode: str, dataset: str = "val", version: str = "active_version"):
        """Évalue les prédictions du LLM selon le mode sélectionné."""

        datasets = {
            "val": self.X_val,
            "test": self.X_test,
        }

        if dataset not in datasets:
            raise ValueError(f"Dataset inconnu : {dataset}")

        if mode not in ["Job", "Seniority", "Stack", "Full", "Job_Stack", "Company"]:
            raise ValueError(f"Mode inconnu : {mode}")

        data = datasets[dataset].copy()
        
        # Ne pas prendre les lignes qui ne contiennent pas de valeurs pour l'entreprise        
        if mode == "Company":
            # Exclure les offres sans nom d'entreprise.
            data = data.dropna(subset=["entreprise"])

            # Exclure également les noms vides.
            data = data[data["entreprise"].astype(str).str.strip().ne("")]
            data["company_normalized"] = data["entreprise"] # colonne attendue par le llm

        data = data.reset_index(drop=True)
        
        X = data.drop(columns=["Job_cat", "Seniority", "Stack required", "Stack desired","company_true"],errors="ignore")
        
        # Une seule inférence pour tous les modes
        res = self.extract_entities(mode, X, version=version).reset_index(drop=True)

        scores = {}

        classifications = {
            "Job": ("Job_cat", "job_predicted"),
            "Seniority": ("Seniority", "seniority_llm"),
        }

        for task, (true_col, pred_col) in classifications.items():

            # Job_Stack évalue uniquement Job
            if mode not in [task, "Full"] and not (mode == "Job_Stack" and task == "Job"):
                continue

            # Compatibilité Seniority v1-v3
            if task == "Seniority" and pred_col not in res.columns:
                res[pred_col] = self._seniority_from_levels(res)

            y_true = data[true_col].astype(str).str.strip()
            y_pred = res[pred_col].fillna("ERREUR").astype(str).str.strip()

            # Préfixes pour les modes multi-tâches
            prefix = (f"{task.lower()}_" if mode in ["Full", "Job_Stack"] else "")

            scores[f"{prefix}accuracy"] = accuracy_score(y_true, y_pred)

            scores[f"{prefix}macro_f1"] = f1_score(y_true,y_pred,labels=y_true.unique(),average="macro",zero_division=0)

            scores[f"{prefix}nb_erreurs"] = int((y_true != y_pred).sum())

            # Colonnes pour analyser les erreurs
            res[f"{true_col}_vrai"] = y_true

            correct_col = (f"{task.lower()}_correct" if mode in ["Full", "Job_Stack"] else "correct")

            res[correct_col] = y_true == y_pred

        # Stacks
        if mode in ["Stack", "Full", "Job_Stack"]:

            y_req = data["Stack required"].apply(to_set).apply(clean_stack)
            y_des = data["Stack desired"].apply(to_set).apply(clean_stack)
            y_global = [required | desired for required, desired in zip(y_req, y_des)]

            pred_req = res["stack_required"].apply(to_set).apply(clean_stack)
            pred_des = res["stack_desired"].apply(to_set).apply(clean_stack)
            pred_global = [required | desired for required, desired in zip(pred_req, pred_des)]
            
            res["all_technologies"] = [sorted(stack) for stack in pred_global]
            res["all_technologies"] = res["all_technologies"].apply(to_set).apply(clean_stack)

            scores.update({
                "required": self._eval_stack(y_req, pred_req),
                "desired": self._eval_stack(y_des, pred_des),
                "globale": self._eval_stack(y_global, pred_global)
            })

            # Vérité terrain
            res["Stack required_vrai"] = data["Stack required"]
            res["Stack desired_vrai"] = data["Stack desired"]

            # Analyse des erreurs
            res["required_missing"] = [sorted(true - pred) for true, pred in zip(y_req, pred_req)]
            res["required_extra"] = [sorted(pred - true) for true, pred in zip(y_req, pred_req)]
            res["desired_missing"] = [sorted(true - pred) for true, pred in zip(y_des, pred_des)]
            res["desired_extra"] = [sorted(pred - true) for true, pred in zip(y_des, pred_des)]

        if mode == "Company":
            # Pour clean les nom des entreprises
            y_true = data["company_true"].astype(str).str.strip().str.casefold()
            y_pred = res["company_name_llm"].fillna("ERREUR").astype(str).str.strip().str.casefold()

            scores["accuracy"] = accuracy_score(y_true, y_pred)
            scores["nb_erreurs"] = int((y_true != y_pred).sum())
            scores["nb_total"] = len(y_true)

            # Comparaison des résultats pour analyser les erreurs
            res["company_true"] = y_true
            res["correct"] = y_true == y_pred

        return scores, res
    
    def evaluate_prompt_versions(self,mode: str = "All",dataset: str = "val",versions: list | None = None):
        """Évalue les versions des prompts et sauvegarde scores et prédictions."""

        modes = {
            "Job_Stack": "job_and_stack",
            "Job": "job_classification",
            "Seniority": "seniority_classification",
            "Stack": "stack_extraction",
            "Full": "full_extraction",
            "Company": "company_extraction"
        }

        if mode != "All" and mode not in modes:
            raise ValueError(f"Mode inconnu : {mode}")

        datasets = {"val": self.X_val,"test": self.X_test,}

        if dataset not in datasets:
            raise ValueError(f"Dataset inconnu : {dataset}")

        # Tous les modes ou un seul
        selected_modes = modes if mode == "All" else {mode: modes[mode]}

        # Dossier de sauvegarde
        output_dir = Path(f"src/transformation/evaluation_llm/{dataset}")

        ground_truth = datasets[dataset].reset_index(drop=True)

        # Colonnes de vérité terrain à conserver avec les prédictions
        truth_columns = {
            "Job": ["Job_cat"],
            "Seniority": ["Seniority"],
            "Stack": ["Stack required", "Stack desired"],
            "Full": ["Job_cat","Seniority","Stack required","Stack desired"],
            "Job_Stack": ["Job_cat","Stack required","Stack desired"],
            "Company": ["company_true"]
        }

        all_results = []

        for current_mode, entity in selected_modes.items():

            # Récupérer les versions propres à chaque prompt
            if versions is None:
                current_versions = [
                    key for key in self.instructions[entity]
                    if key.startswith("v") and key[1:].isdigit()
                ]
            else:
                current_versions = versions

            current_versions = sorted(current_versions,key=lambda v: int(v[1:]))
            
            if current_mode == "Company":
                        # Appliquer le même filtre que dans evaluate_prompt().
                        ground_truth = ground_truth.dropna(subset=["entreprise"])
                        ground_truth = ground_truth.loc[ground_truth["entreprise"].astype(str).str.strip().ne("")]
                        
            ground_truth = ground_truth.reset_index(drop=True)

            for version in current_versions:

                print(f"\nÉvaluation : {current_mode} - {version}")

                result = {"mode": current_mode,"version": version,}

                try:
                    
                    scores, predictions = self.evaluate_prompt(mode=current_mode,dataset=dataset,version=version)

                    # Conserver la vérité terrain avec les prédictions
                    predictions = predictions.reset_index(drop=True).copy()

                    if len(predictions) != len(ground_truth):
                        raise ValueError("Nombre de prédictions différent du dataset "f"({len(predictions)} vs {len(ground_truth)})")

                    for col in truth_columns[current_mode]:
                        predictions[f"{col}_true"] = ground_truth[col]

                    # Sauvegarder les prédictions de cette version
                    predictions_path = output_dir / (f"predictions_{dataset}_"f"{current_mode.lower()}_{version}.parquet")

                    predictions.to_parquet(predictions_path,index=False)

                    # Ajouter les métriques
                    result.update(pd.json_normalize(scores, sep="_").iloc[0].to_dict())

                    result["status"] = "OK"

                except Exception as error:
                    result["status"] = "ERREUR"
                    result["erreur"] = str(error)

                    print(f"Erreur : {error}")

                # Fichier des scores du mode courant
                scores_path = output_dir / (f"results_{dataset}_{current_mode.lower()}.csv")

                # Conserver les autres versions déjà évaluées
                if scores_path.exists():
                    results = pd.read_csv(scores_path)

                    results = results[results["version"] != version]
                else:
                    results = pd.DataFrame()

                # Ajouter les résultats de la version courante
                results = pd.concat([results, pd.DataFrame([result])],ignore_index=True)

                # Trier les versions
                results = results.sort_values("version",key=lambda s: s.str.extract(r"v(\d+)")[0].astype(int))

                # Sauvegarder les métriques
                results.to_csv(scores_path, index=False)

                all_results.append(result)

        return pd.DataFrame(all_results)
    
    def print_config(self):
        print("="*30,"LLM Extractor", "="*30)
        
        for nom,valeur in vars(self).items():
            print(f"{nom} :\t{valeur}")
            
        print("="*75)
    
    def extract_best_models(self, data: pd.DataFrame,skip=False) -> pd.DataFrame:
        """Combine les prédictions des meilleurs prompts sélectionnés."""
    
        print("-"*30,"Infering job offers","-"*30)
        
        if skip:
            print("LLM inference skipped.")
            print("-"*81)
            return None
        
        # Skip the infering, for testing for exemple

        try :
            # Job + Stack
            full_predictions = self.extract_entities(mode="Full",data=data)

            # Seniority
            seniority_predictions = self.extract_entities(mode="Seniority",data=data)

            seniority_predictions["seniority_llm"] = (self._seniority_from_levels(seniority_predictions))

            result = full_predictions.drop(columns=["seniority_llm","reason_seniority"],errors="ignore").reset_index(drop=True)

            result["seniority_llm"] = (seniority_predictions["seniority_llm"].reset_index(drop=True))
            
        except Exception as e:
            raise RuntimeError(f"LLM inference failed: {e}") from e 
        
        print("-"*81)
        
        return result
if __name__ == "__main__":

    llm = LLMExtractor()
    llm.evaluate_prompt_versions(mode="Company",dataset="val",versions = ["v1"])
    llm.evaluate_prompt_versions(mode="Company",dataset="test",versions = ["v1"])