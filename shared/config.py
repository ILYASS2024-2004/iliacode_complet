"""Configuration commune et chemins du projet ILIACode."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # La configuration fonctionne aussi sans python-dotenv.
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")

DEPOT_DIR = BASE_DIR / "brique3_rag" / "depot_entreprise"
ACL_POLICY_PATH = BASE_DIR / "brique3_rag" / "acl_policy.json"
REGLAGES_PATH = BASE_DIR / "brique1_nlp" / "reglages.json"
BRIQUE2_CONFIG_PATH = BASE_DIR / "brique2_serving" / "config_brique2.json"
LOGS_DIR = BASE_DIR / "brique6_platform" / "backend" / "logs"
SESSIONS_DIR = LOGS_DIR / "sessions"
RESULTS_EVAL_PATH = BASE_DIR / "brique5_sec_eval" / "results" / "metrics_eval.json"
RESULTS_SEC_PATH = BASE_DIR / "brique5_sec_eval" / "results" / "metrics_security.json"

CLE_ILIACODE = os.getenv("CLE_ILIACODE", "")
URL_COLAB_VLLM = os.getenv("URL_COLAB_VLLM", "http://127.0.0.1:8000/v1")

USE_MOCKS = False
