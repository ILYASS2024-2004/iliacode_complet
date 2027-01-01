# Tableau de couverture · Matrice QA API Brique 6

| IDs | Couche | Fichier / test | Statut | Notes |
| --- | --- | --- | --- | --- |
| 01–02 | Playwright API + pytest | `qa/api/tests/mock_matrix.spec.ts`, `backend/tests/test_trace.py` | Implémenté | Vivacité et état `mock` |
| 03–11 | Playwright API + pytest | `mock_matrix.spec.ts`, `test_orchestration.py` | Implémenté | Identité 401, rôle 403, session 404, bornes 8000/8001 et `max_tokens` 63/4097 |
| 12–19 | Playwright API + pytest | `mock_matrix.spec.ts`, `test_orchestration.py` | Implémenté | FR/EN/Darija/Arabizi (`jereb`), priorité, intention forcée, schéma JSON |
| 20–21, 23 | Playwright API + pytest | `mock_matrix.spec.ts`, `test_api.py` | Implémenté | `text/event-stream`, ordre `meta → done` unique, assemblage |
| 22, 24–25 | Playwright API + pytest | `upstream_matrix.spec.ts`, `test_orchestration.py` | Implémenté | Barrière SSE : aucun texte avant la revue de sortie, frames fragmentées, UTF-8 arabe coupé |
| 26–27 | pytest | `test_api.py` (`test_real_guard_and_canary`, `test_incomplete_integrations`) | Implémenté | Verdict `BLOCKED` et refus `503` sur verdict invalide |
| 28–36 | Playwright API + pytest | `upstream_matrix.spec.ts`, `test_api.py`, `test_orchestration.py` | Implémenté | Opt-in externe, modèle, plafond `max_tokens`, `reasoning_content` masqué, 401/429/504, EOF partiel sans `done` |
| 37–41 | pytest (doubles) | `test_api.py`, `test_sovereign_retrieval.py` | Partiel (B3/B4) | Contrats vérifiés par doubles locaux ; exécution réelle dépend de B3/B4 |
| 42–46 | Playwright API + pytest | `mock_matrix.spec.ts`, `upstream_matrix.spec.ts`, `test_orchestration.py` | Implémenté | UUID serveur, `X-Request-ID` sur 422, propagation aval, corrélation SSE, confidentialité des logs |
| 47–48 | pytest (contrats) | `resilience.py`, `test_orchestration.py` | Partiel (B4) | Cleanup d'annulation et absence de rejeu côté B6 ; l'arrêt réel d'un outil synchrone dépend de B4 |
| 49–51 | Playwright API + pytest | `upstream_matrix.spec.ts`, `test_orchestration.py` | Implémenté | Retry borné sur sonde `/models`, breaker `OPEN` puis `HALF_OPEN → CLOSED` |
| 52–53 | pytest | `test_api.py` (`test_memory_reset_rejects_stale_persist`), `resilience.py` | Implémenté | Limiteur d'admission et conflit de révision `409` |
| 54 | pytest | `test_orchestration.py` (`/api/ready`) | Implémenté | Modèle configuré / mock distingué d'un index RAG `degraded` |
| 55 | Playwright API + pytest | `mock_matrix.spec.ts`, `test_orchestration.py` | Implémenté | Séries Prometheus bornées, `/metrics` exclu |
| 56 | Opt-in réel | `test_sovereign_retrieval.py` (`ILIACODE_LIVE_TESTS=1`) | Désactivé (volontairement) | Nécessite vLLM B2 + index RAG B3 actifs |

