# ILIACode · Brique 6 · Guide d'orchestration et de démonstration

Ce document décrit l'architecture réelle de la couche d'orchestration FastAPI (Brique 6), ses mécanismes de traçabilité, de résilience, de monitoring Prometheus/Grafana, la suite QA API Playwright et le scénario de soutenance.

---

## 1. Carte des fichiers et fonctions

| Fichier (`brique6_platform/backend/`) | Rôle principal |
| --- | --- |
| `main.py` | Application FastAPI, `lifespan`, CORS (`expose_headers=["X-Request-ID"]`), `/health`, `/api/health`, `/api/status`, `/api/provider/check`, `/api/ready`, `/metrics` |
| `runtime.py` | `BorrowedTransport` (pool TCP partagé sans cookies inter-requêtes) + `lifespan` (`app.state.transport`, `capacity`, `metrics`) |
| `request_context.py` | Middleware ASGI pur `RequestContext` : UUIDv4 serveur, `ContextVar` nettoyés dans `finally`, en-tête `X-Request-ID`, métriques HTTP (hors `/metrics`) |
| `technical_logging.py` | `record()` : logs JSON techniques à champs fermés (aucun prompt, token, cookie, session_id ni exception brute) |
| `technical_metrics.py` | `Metrics` : registre Prometheus isolé par app, cardinalité strictement bornée |
| `resilience.py` | `Circuit` (`CLOSED → OPEN → HALF_OPEN → CLOSED/OPEN`), `retry_idempotent_read` (lectures sûres uniquement), `Capacity`, `blocking`, `bounded_chat` |
| `router_intention.py` | `detecter_type`, `parameters`, `resolve_policy` (source unique de résolution d'intention et de profil) |
| `chat_service.py` | `prepare_chat` partagé entre JSON (`/api/chat`) et SSE (`/api/chat/stream`), barrière de verdict de garde, `first_content`, événement terminal unique |
| `orchestrateur.py` | `MockProvider`, `DemoProvider` (DeepSeek temporaire, `reasoning_content` ignoré, retry sur `/models` uniquement), `SovereignProvider` (B1–B5, sans fallback externe) |
| `routes_chat.py` | Handlers HTTP/SSE fins déléguant à `bounded_chat` + `prepare_chat` |

---

## 2. Diagrammes d'architecture

### 2.1 Flux global (imports Python vs appels réseau)

```mermaid
flowchart LR
  UI["Frontend Next.js (3000)"] -->|"HTTP REST / SSE"| BE["FastAPI B6 (8000)\nRequestContext · Metrics · Capacity"]
  BE -->|"import Python"| B1["B1 preprocess()"]
  BE -->|"import Python"| B5["B5 check_input() / masquer_secrets()"]
  BE -->|"import Python"| B4["B4 run_agent()"]
  B4 -->|"import Python"| B3["B3 search_rag() (ChromaDB + BM25)"]
  B4 -->|"HTTP Bearer CLE_ILIACODE"| B2["B2 vLLM Colab"]
  BE -.->|"HTTP opt-in (api_demo)"| DS["DeepSeek API"]
  PROM["Prometheus (9090)"] -->|"scrape /metrics"| BE
  GRAF["Grafana (3001)"] -->|"PromQL"| PROM
```

### 2.2 Séquence JSON vs SSE (avec coupure après HTTP 200)

```mermaid
sequenceDiagram
  participant C as Client
  participant M as RequestContext
  participant S as chat_service / resilience
  participant P as Provider (Mock/Demo/B4)
  C->>M: POST /api/chat/stream
  M->>S: UUID4 + ContextVar
  S->>P: prepare() + check garde
  S-->>C: HTTP 200 text/event-stream + X-Request-ID
  S-->>C: event: meta (request_id, intent, policy)
  P-->>S: delta #1
  S-->>C: event: delta ("First ")
  P--xS: EOF sans [DONE]
  S-->>C: event: error (aucun event: done, aucun rejeu)
  M->>M: reset ContextVars + log termination
```

### 2.3 Machine à états du Circuit Breaker

```mermaid
stateDiagram-v2
  [*] --> CLOSED
  CLOSED --> OPEN: failures >= threshold (dépendances seules)
  OPEN --> HALF_OPEN: cooldown écoulé (1 seule sonde autorisée)
  HALF_OPEN --> CLOSED: sonde réussie
  HALF_OPEN --> OPEN: sonde échouée
```

> Les erreurs RBAC (`403`), entrées invalides (`400`/`422`), conflits (`409`), verdicts `BLOCKED` et annulations client ne font **jamais** ouvrir le circuit.

---

## 3. Commandes exactes

### 3.1 Backend local (mode mock)

```sh
source brique6_platform/backend/.venv/bin/activate
AI_MODE=mock python -m uvicorn brique6_platform.backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3.2 Docker Compose (backend seul ou + Prometheus/Grafana)

```sh
# Backend mock uniquement
docker compose -f ops/docker-compose.yml up --build

# Avec stack de monitoring (Prometheus 9090 + Grafana 3001)
docker compose -f ops/docker-compose.yml --profile monitoring up --build
```

- Backend : `http://127.0.0.1:8000` (Swagger : `/docs`, readiness : `/api/ready`, métriques : `/metrics`)
- Prometheus : `http://127.0.0.1:9090`
- Grafana : `http://127.0.0.1:3001` (`admin` / `iliacode-local` par défaut, modifiable via `GRAFANA_ADMIN_PASSWORD`)

### 3.3 Tests automatisés

```sh
# Backend pytest + ruff
brique6_platform/backend/.venv/bin/python -m pytest brique6_platform/backend/tests -v
brique6_platform/backend/.venv/bin/ruff check brique6_platform/backend

# Playwright API QA (nécessite npm ci dans brique6_platform/qa/api)
cd brique6_platform/qa/api
npm ci
npm run typecheck
B6_QA_BASE_URL=http://127.0.0.1:8107 npx playwright test

# k6 (si installé localement)
k6 run -e B6_BASE_URL=http://127.0.0.1:8107 perf/k6/smoke.js
```

---

## 4. Démonstration de panne contrôlée (sans redémarrer B6)

1. Lancer le backend en `api_demo` pointant vers un double HTTP loopback (voir `qa/api/src/mock_upstream.ts`) avec `B6_CIRCUIT_THRESHOLD=3` et `B6_CIRCUIT_COOLDOWN=15`.
2. Envoyer 3 requêtes retournant `502` : `b6_circuit_state{provider="api_demo"}` passe de `0` à `2` (`open`).
3. La 4e requête échoue immédiatement en `503 Provider circuit open` **sans nouvel appel aval**.
4. `/api/ready` retourne `503` avec `breakers.api_demo = "open"`, tandis que l'état `rag_index` reste rapporté séparément (`degraded` si manifeste absent).
5. Après 15s, la prochaine requête passe en sonde `HALF_OPEN` (`1`) ; un succès referme le circuit (`0` = `CLOSED`).
6. Pendant la fenêtre de panne, l'alerte Prometheus `B6CircuitBreakerOpen` passe en `FIRING`, puis revient à `INACTIVE` après fermeture.

---

## 5. Plan de soutenance (38 minutes)

1. **0–5 min** · Contexte ILIACode, rôle de B6, périmètre (1 worker, pas de Redis/K8s/Loki/Tempo).
2. **5–12 min** · Contrats `shared/FORMATS.txt`, `chat_service.py`, `router_intention.py` (politique explicite vs détectée).
3. **12–18 min** · Démo live d'une requête multilingue : `X-Request-ID`, logs JSON sans données privées, stream SSE et métriques `/metrics`.
4. **18–26 min** · Résilience : coupure SSE après HTTP 200 (sans `done` ni rejeu), ouverture circuit breaker, rejet rapide, alerte Prometheus, récupération.
5. **26–32 min** · Tests automatisés (`pytest` + Playwright API QA + barrière de progression + UTF-8 arabe coupé) et `k6`.
6. **32–38 min** · Limites connues (état in-process 1 worker, annulation non préemptive d'outils synchrones B4, métriques GPU/vLLM non observables depuis B6) et questions jury.

---

## 6. Tableau de lien avec le cours (formules vs mesures B6)

| Concept | Formule théorique | Mesurable depuis B6 ? | Observation / limite |
| --- | --- | --- | --- |
| Température softmax | $p_i = \frac{e^{z_i / T}}{\sum_j e^{z_j / T}}$ | Paramètre envoyé uniquement | B6 transmet `temperature` via `reglages.json` (B1) |
| Fertilité tokeniseur | $n_{\text{tokens}} / m_{\text{mots}}$ | Non (interne B1) | Calculée par B1 (`preprocess.py:estimer_fertilite`) |
| Prefill théorique | $\frac{2 \cdot N \cdot n}{P}$ | Non (interne GPU/vLLM) | Dépend de $P$ FLOP/s du GPU Colab (B2) |
| Lecture mémoire | $\text{bytes} / \text{BW}$ | Non (interne GPU/vLLM) | Dépend de la bande passante mémoire HBM |
| Cache KV par token | $L \times 2 \times H_{kv} \times d_h \times \text{octets}$ | Non (interne vLLM) | Non exposé par HTTP standard |
| Débit théorique | $1000 \times \text{batch}_{\text{eff}} / \text{step\_ms}$ | Non (interne vLLM) | Ne jamais confondre VU k6 avec batch GPU |
| Temps 1er fragment public | $t_{\text{delta}_1} - t_{\text{ingress}}$ | **Oui** (`b6_first_content_seconds`) | Distinct du TTFT moteur et de `event: meta` |

---

## 7. Nettoyage

```sh
docker compose -f ops/docker-compose.yml --profile monitoring down

```


## Tester les alertes sans L4

Depuis la racine du dépôt, utiliser une pile mock locale. Le port 8001 laisse le backend de travail sur 8000 disponible.

```sh
B6_PORT=8001 docker compose -f ops/docker-compose.yml --profile monitoring up -d --build
curl -fsS http://127.0.0.1:8001/api/status
```

Le notebook B2 fixe `MAX_NUM_SEQS=32`. La valeur B6 de 24 est un plafond de départ par worker ; sa valeur optimale pour le GPU demande une mesure. À la 21e admission simultanée, B6 ouvre le circuit de surcharge, laisse finir les chats admis et répond 429 aux nouvelles admissions. Il referme à 16 chats actifs. Les requêtes de santé restent accessibles. Le breaker fournisseur, indépendant, ouvre sur les échecs aval et refuse en 503. Un VU k6 représente un utilisateur virtuel : il peut attendre ou initialiser sa session sans occuper de place de génération.

| Essai | Commande depuis la racine | Observation |
| --- | --- | --- |
| Frontière exacte 20/21, récupération à 16 et refus du garde | `brique6_platform/backend/.venv/bin/python -m pytest -q brique6_platform/backend/tests/test_orchestration.py -k 'load_circuit or security_signal'` | Assertions déterministes, aucun appel à Colab |
| Breaker fournisseur et récupération dans le même processus | `(cd brique6_platform/qa/api && npm ci && npm test -- -g '50-51')` | Double HTTP local, rejet rapide sans appel supplémentaire puis reprise |
| Refus d’accès | `curl -i 'http://127.0.0.1:8001/api/sessions?role=dev'` sans cookie | 401 ; la règle Grafana de sécurité peut déclencher sur un seul événement |
| Surcharge | `k6 run -e B6_PROFILE=30vu -e B6_BASE_URL=http://127.0.0.1:8001 perf/k6/profiles.js` | Surveiller `b6_active_chats`, `b6_overload_open` et les rejets 429 |
| Notifications et résolution | Grafana → Alerting → Alert rules, Contact points | Évaluation toutes les 10 s. Les événements brefs de sécurité/surcharge restent visibles deux minutes. La politique groupe les occurrences et envoie aussi les résolutions. |

Prometheus écoute sur http://127.0.0.1:9090 et Grafana sur http://127.0.0.1:3001. Pour activer la livraison réelle, fournir dans l’environnement du terminal `GF_SMTP_ENABLED=true`, `GF_SMTP_HOST`, `GF_SMTP_USER`, `GF_SMTP_PASSWORD` et `GF_SMTP_FROM_ADDRESS` correspondant au relais autorisé. Garder le mot de passe dans le gestionnaire de secrets ou le shell local. Recréer Grafana avec la même configuration Compose :

```sh
B6_PORT=8001 docker compose -f ops/docker-compose.yml --profile monitoring up -d --no-deps grafana
```

Le destinataire provisionné est **ayoubameur.tech@gmail.com**. Dans **Contact points → ayoub-email → Test**, vérifier la réception dans la boîte, puis provoquer un 401 pour valider également la règle et sa politique. SMTP est désactivé par défaut. Une règle en état *Firing* prouve son évaluation ; seule la réception confirme la livraison finale. Les messages identifient des catégories techniques, sans question, réponse, cookie ou clé.

### Coupure du tunnel Colab

En mode souverain configuré, une sonde authentifiée lit le catalogue vLLM toutes les 10 secondes (timeout 5 s). Trois échecs successifs ouvrent le circuit `vllm_catalog`. Grafana observe `b6_circuit_state{provider="vllm_catalog"} == 2` via la règle « Circuit fournisseur ouvert ». Pendant l'ouverture, les nouveaux chats valides reçoivent HTTP 429 avant le début du flux. La sonde réessaie après le délai du circuit ; un catalogue valide rétablit les admissions. Une URL de tunnel remplacée doit être configurée sur le backend avant redémarrage. La sonde mesure l'accessibilité du service, sans déterminer la cause physique de la panne.
