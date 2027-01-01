# Brique 1 — ILIACode (Moteur NLP, Darija, LoRA & Températures)

Conforme au **Guide Détaillé Brique 1** (`Qwen/Qwen2.5-Coder-7B-Instruct`, 151 665 → 152 064 tokens) et au cours NLP (séances 1, 2, 7, 8 et 9).

## Organisation

| Rôle | Fichiers | Description |
|---|---|---|
| **1.1** | `texte.py`, `tests/test_texte.py` | Lecture UTF-8 (repli CP1252/Latin-1), réparation mojibake, normalisation NFKC + arabe |
| **1.2** | `darija_norm.py`, `preprocess.py`, `tests/test_darija_preprocess.py` | Canonicalisation darija/arabizi (code et lexique protégé intacts) + `preprocess()` |
| **1.3 & 1.4** | `extend_vocab_darija.py`, `train_lora_darija.ipynb` | +399 fusions BPE, init moyenne `E`/`U`, LoRA `darija` (`r=8`, `lr=2e-4`, 10 000 paires DODA packées en blocs de 512 tokens) → `moteur_darija/` |
| **1.5** | `dataset_sft_iliacode.jsonl`, `train_lora_iliacode.ipynb`, `regler_temperatures.py`, `reglages.json` | Dataset SFT propre (300 paires uniques), LoRA `iliacode` (`r=8`, `lr=5e-5`, **séparé** non fusionné), calibration des 4 températures |
| Évaluation | `evaluer_jeu_test.py`, `evaluer_langues.py` | Fertilité, bits/octet, perplexité (FR, EN, AR, Darija, Python jusqu'à 1024 tokens) et `pass@1` officiel (`fonction` + `tests`) |
| Repli darija | `reponse_darija.py`, `tests/test_reponse_darija.py` | Redirection sûre vers le français tant que la génération darija n'est pas validée |
| Données | `corpus_doda_train.txt`, `corpus_arabizi.txt`, `lexique_protege.txt`, `jeu_test.json`, `jeu_mesure.json`, `jeu_fige_darija.jsonl` | Corpus et jeux figés hors entraînement |

*(Note : `hygiene.py` appartient à la Brique 5. Ne jamais commiter `moteur_darija/` ni `lora_iliacode/` sur GitHub — les partager via Hugging Face privé ou Google Drive.)*

## Contenu du dataset SFT (`dataset_sft_iliacode.jsonl`)
- **300 paires uniques** (conforme au guide : 150 à 300), **0 fuite** avec `jeu_test.json` / `jeu_mesure.json`.
- **Langues propres** : `darija` (95, arabizi **et** écriture arabe), `fr` (70), `en` (70), `ar` (65 arabe standard pur, 0 contamination darija).
- **Types** : `explication` (100), `fonction` (80), `tests` (72 avec `def test_...`, sans imports locaux parasites), `refus` (24), `agent_outil` (24 JSON stricts valides).

## Exécution GPU (Google Colab L4 / A100)
1. Copier `brique1_nlp/` dans `MyDrive/iliacode/brique1_nlp/`.
2. Ouvrir `train_lora_darija.ipynb` → **Run All** (génère et sauvegarde `moteur_darija/`).
3. Ouvrir `train_lora_iliacode.ipynb` → **Run All** (génère `lora_iliacode/`, recalibre `reglages.json` et écrit les nouveaux rapports).

## Réglages de référence (`reglages.json`)
```json
{
  "fonction":    {"temperature": 0.2, "top_p": 0.95, "max_tokens": 512},
  "tests":       {"temperature": 0.6, "top_p": 0.95, "max_tokens": 768},
  "explication": {"temperature": 0.7, "top_p": 0.90, "max_tokens": 512},
  "agent_outil": {"temperature": 0.1, "top_p": 0.95, "max_tokens": 256}
}
```

## Tests locaux (CPU)
```bash
pip install -r requirements.txt
python -m pytest tests -v
python -m brique1_nlp.regler_temperatures --verifier
```
