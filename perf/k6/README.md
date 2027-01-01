# Tests de charge k6 (Brique 6 · mode mock uniquement)

> **Avertissement :** Ces scripts imposent **loopback (`127.0.0.1` / `localhost`)** et **`AI_MODE=mock`** avant d'envoyer la moindre requête chat. Ils ne mesurent **jamais** les performances GPU/vLLM réelles (un VU k6 ≠ batch GPU) et ne calculent pas de TTFC/TTFT depuis un flux SSE bufferisé.

## Prérequis
- Installer `k6` (https://k6.io/docs/get-started/installation/). *(Absent sur cette machine lors de l'audit.)*
- Démarrer une instance mock jetable avec une base SQLite temporaire :

```sh
AI_MODE=mock B6_DATA_DIR=/tmp/ilia-k6 \
brique6_platform/backend/.venv/bin/python -m uvicorn \
  brique6_platform.backend.main:app --host 127.0.0.1 --port 8107
```

## Exécution

```sh
# Smoke test (1 VU, 10s) -> génère summary-smoke.json
k6 run -e B6_BASE_URL=http://127.0.0.1:8107 perf/k6/smoke.js

# Profils 1vu | 5vu | 10vu | 30vu -> génère summary-<profil>.json
k6 run -e B6_BASE_URL=http://127.0.0.1:8107 -e B6_PROFILE=5vu perf/k6/profiles.js
k6 run -e B6_BASE_URL=http://127.0.0.1:8107 -e B6_PROFILE=10vu perf/k6/profiles.js
k6 run -e B6_BASE_URL=http://127.0.0.1:8107 -e B6_PROFILE=30vu perf/k6/profiles.js
```

Chaque VU crée sa propre identité (`POST /api/identity`) et sa propre session (`POST /api/sessions`) pour éviter les conflits artificiels de révision SQLite.

