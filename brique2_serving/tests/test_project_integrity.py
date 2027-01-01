"""Tests d'integrite globale Brique 2 : notebooks, arbitrage L4, PDF final et coherence monorepo."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from brique2_serving.client_vllm import DEFAULT_MODEL_NAME

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
B2_DIR = ROOT_DIR / "brique2_serving"


def _verifier_ast_notebook(nb_path: Path, min_cells: int = 5) -> None:
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4, f"{nb_path.name} : nbformat != 4"
    assert len(nb["cells"]) >= min_cells, f"{nb_path.name} : trop peu de cellules"
    for idx, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            cleaned = "\n".join(
                "pass" if ligne.lstrip().startswith(("!", "%")) else ligne
                for ligne in "".join(cell["source"]).splitlines()
            )
            try:
                ast.parse(cleaned)
            except SyntaxError as exc:
                pytest.fail(f"Erreur de syntaxe dans {nb_path.name} cellule {idx}: {exc}")


def test_notebooks_production_brique2_valides_et_ast_ok() -> None:
    """Verifie le format nbformat=4 et la syntaxe AST Python de tous les notebooks presents."""
    assert (B2_DIR / "launch_vllm.ipynb").is_file()
    assert (B2_DIR / "colab_arbitrage_vllm_E1_vs_E3.ipynb").is_file()
    for nb_path in sorted(B2_DIR.glob("*.ipynb")):
        _verifier_ast_notebook(nb_path)

    arb_txt = (B2_DIR / "colab_arbitrage_vllm_E1_vs_E3.ipynb").read_text(encoding="utf-8")
    assert "E1_gptq_marlin_vllm_ready" in arb_txt
    assert "gptq_marlin" in arb_txt
    assert "--model-impl" in arb_txt
    assert "comparer_bruit_cours" in arb_txt

    lv_txt = (B2_DIR / "launch_vllm.ipynb").read_text(encoding="utf-8")
    assert "KhadijaOuf/moteur-darija-gptq" in lv_txt
    assert "KhadijaOuf/lora-iliacode" in lv_txt
    assert "moteur_darija_gptq" in lv_txt
    assert "--quantization" in lv_txt
    assert "--enable-lora" in lv_txt
    assert "brique2_serving.client_vllm" in lv_txt


def test_resultats_arbitrage_l4_pdf_et_choix_moteur_coherents() -> None:
    """Verifie la presence et la coherence des resultats L4, du PDF final, de choix_moteur.md et de config_brique2.json."""
    res_dir = B2_DIR / "resultats_finaux_brique2"
    ra_path = res_dir / "arbitrage_vllm_final" / "resultats_arbitrage_vllm.json"
    assert ra_path.is_file()
    assert (res_dir / "arbitrage_vllm_final" / "rapport_arbitrage_vllm_E1_vs_E3.md").is_file()
    assert len(list((res_dir / "arbitrage_vllm_final" / "graphs").glob("*.png"))) == 4
    assert (res_dir / "rapport_final_complet_brique2_iliacode.pdf").is_file()

    ra = json.loads(ra_path.read_text(encoding="utf-8"))
    gt = next(m for m in ra["modeles"] if m["id"] == "GT_16bits")
    e1 = next(m for m in ra["modeles"] if m["id"] == "E1_marlin")
    e3 = next(m for m in ra["modeles"] if m["id"] == "E3_asym")
    assert gt["statut"] == "termine"
    assert e1["statut"] == "termine"
    assert e3["statut"] == "incompatible_vllm"
    assert e1["vllm_logs_reels"]["marlin_layers_count"] == 112
    assert e1["vllm_logs_reels"]["kv_cache_tokens_reel"] == 245760

    choix_txt = (B2_DIR / "choix_moteur.md").read_text(encoding="utf-8")
    assert "[À compléter" not in choix_txt
    assert "ADOPTÉ" in choix_txt
    assert "+1,77 %" in choix_txt
    assert "8,2695" in choix_txt

    # Verifications croisees automatiques lorsque PR 1 (config_brique2.json) est fusionnee
    cfg_path = B2_DIR / "config_brique2.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert cfg["modele"]["statut_adoption"] == "ADOPTE"
        assert cfg["modele"]["config_adoptee"] == "E1_gptq_b4_da0_sym1_c192_gs32"
        assert cfg["modele"]["use_lora"] is True
        assert cfg["gptq"]["group_size_defaut"] == 32
        assert cfg["calibration"]["taille_defaut"] == 192
        assert cfg["vllm"]["quantization"] == "gptq_marlin"
        assert cfg["vllm"]["model_impl"] == "vllm"
        assert cfg["vllm"]["served_model_name"] == DEFAULT_MODEL_NAME
        mes = cfg["vllm"]["mesures_reelles_l4"]
        assert mes["marlin_layers"] == e1["vllm_logs_reels"]["marlin_layers_count"]
        assert mes["kv_cache_tokens"] == e1["vllm_logs_reels"]["kv_cache_tokens_reel"]
        assert mes["b30_debit_total_tok_s"] == pytest.approx(e1["bench_b30"]["debit_total_tokens_s"])
        assert mes["b30_latence_p95_sec"] == pytest.approx(e1["bench_b30"]["latence_p95_sec"])
        assert mes["pass1_avec_lora_pct"] == pytest.approx(e1["pass1_avec_lora"]["global"]["taux_pct"])
        assert mes["pass5_avec_lora_pct"] == pytest.approx(e1["pass5_avec_lora"]["pass_at_5_moy_pct"])

    # Verifications croisees automatiques lorsque PR 2 (quantification_4configs) est fusionnee
    q4_dir = res_dir / "quantification_4configs"
    if q4_dir.is_dir():
        assert (q4_dir / "resultats_finale_4configs.json").is_file()
        assert (q4_dir / "rapport_final_moteur_darija.md").is_file()
        assert len(list((q4_dir / "graphs").glob("*.png"))) == 4


def test_integration_reglages_b1_et_eval_manifest() -> None:
    """Verifie la compatibilite avec brique1_nlp (reel ou stub) et le manifeste d'evaluation B2."""
    reglages_path = ROOT_DIR / "brique1_nlp" / "reglages.json"
    if reglages_path.exists():
        contenu = reglages_path.read_text(encoding="utf-8").strip()
        if contenu.startswith("{"):
            reglages = json.loads(contenu)
            if "_todo" not in reglages:
                assert set(reglages.keys()) == {"fonction", "tests", "explication", "agent_outil"}

    eval_manifest = json.loads(
        (B2_DIR / "eval_datasets_gptq" / "eval_splits_manifest.json").read_text(encoding="utf-8")
    )
    assert eval_manifest
