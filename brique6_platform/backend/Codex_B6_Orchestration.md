# ILIACode · B6 · Implementation brief for Codex

Work as the engineer responsible for Ayoub's FastAPI AI orchestration layer. IMPLEMENT, RUN, VERIFY and DOCUMENT the following changes in the current ILIACode_repo checkout. This is an implementation task. Proceed through all phases in order without waiting for approval between phases. Keep working code at each milestone. Use existing repository conventions. Report and write the demo guide in French.

## Scope and baseline

The read-only audit saw branch brique6_crypto at 0ce2a9f9b0b018c885474c91d622930cbd0c7fd9 plus local work. Check current HEAD, status, instructions and diffs first. Preserve all existing changes, especially backend/main.py, backend/requirements.txt, frontend/next.config.mjs and untracked backend/tests/test_sovereign_retrieval.py. No checkout, reset, stash, commit, push, deployment or destructive DB actions. If paths have moved follow the current checkout. Use isolated environments, ephemeral ports and temporary test DBs. Never read out secrets, use real user data, consume credits or contact live AI providers during development.

B6 below means brique6_platform/backend. Own orchestration and technical monitoring. Preserve team interfaces, frontend and existing tests. Do not rewrite B1–B5, identity, memory, RBAC, audit or product dashboard. Read their contracts. Reuse the current modular backend and three providers. No extra production services except Prometheus and Grafana. No Redis, load balancer, Kubernetes, Loki or Tempo. Keep technical scope compatible with one backend worker. Document in-process state limitations. Implement each phase with tests and run relevant checks immediately. If a dependency is missing, continue independent work, document the exact gap and never claim an unrun test passed.

## 1. Lock contracts, then extract the smallest useful service

- Inspect B6/main.py, config.py, routes_chat.py (pipeline, events, frames), orchestrateur.py (Chat, provider, MockProvider, DemoProvider, SovereignProvider), router_intention.py (detecter_type, parameters), mocks.py, routes_memory.py, memory_manager.py, audit.py and routes_metrics.py. Read actual frontend consumers, B2 client_vllm.py and B4 agent.py. Run existing safe offline tests first. Record baseline failures separately.
- Add characterization tests for POST /api/chat and /api/chat/stream, model and intent choices, blocked verdict, provider failure and persistence conflict. Preserve cookies, owner/role/session checks, error mappings, language and token limits, frontend event order and JSON types. A blocked response may be delivered successfully yet remains blocked. Keep result internal. Preserve meta, warning, tool, delta, done and error wire formats. Prevent duplicate terminal events. Persist before successful done. Handle failures before response start with existing HTTP semantics and failures after start with the established SSE error schema. Preserve summary scheduling and isolate summary errors.
- Extract shared B6/chat_service.py for JSON and SSE, with thin transport handlers and injectable provider contract (Python Protocol if useful). Reuse provider factory. Share safe async connection pooling via lifespan for outbound demo HTTP without cross-request cookies, credential leakage or mutable per-user state. Close resources on shutdown. Keep blocking operations off event loop. Preserve configuration precedence.
- Put generation policy resolution in one place using existing settings and regex priorities. Respect explicit intent per existing contract. Show requested, resolved and actually applied settings separately where knowable. B4 may force agent_outil and override settings. Never claim max_tokens, temperature or model were used when unknown. Keep current meta fields compatible. Do not invent token counts or add costly LLM classification. Preserve B4's existing iteration limit. Verify via local doubles.
- Preserve sovereign order B1 canonicalization, sanitization, B5 gate, B4 agent which can call B2 and tools including B3. Missing or invalid security verdict must fail closed. Never route sovereign data externally. Keep demo external text strictly opt-in.

## 2. Trace one complete request

- Implement pure ASGI middleware (request_context.py), server-generated UUID4, ContextVar scoped until final response body or cancellation, reset in finally. Return X-Request-ID for success, validation 422, handled errors and unhandled 500, including streams. Check middleware ordering and CORS exposure. Ignore spoofed inbound IDs. Propagate to supported downstream HTTP calls using per-call headers only. Verify isolation across parallel sessions, threads and summaries.
- Add technical_logging.py for allowlisted JSON records with UTC timestamp, request_id, event, bounded stage/mode/intent/outcome, monotonic duration_ms and safe error code. Capture admission, preparation, routing, provider, first public content, persistence, termination and summary when applicable. Never log prompts, generated content, credentials, cookies, session IDs, raw exception strings, URLs with queries or private code. Preserve business audit.
- Keep transport status, chat result, tool status and persistence distinct. Count a single terminal chat outcome per admitted chat, even on disconnect. Log blocked, error, timeout, conflict, cancelled and success distinctly. A successful summary must not change a prior outcome. Document which failures happen before admission.

## 3. Bounded resilience and controlled failures

- Add configurable global deadline, bounded provider timeouts, admission limiter with bounded wait and documented rejection, per-capability circuit breaker shared across requests (not recreated in provider factory), monotonic clock, atomic transitions CLOSED → OPEN → HALF_OPEN → CLOSED or OPEN. Allow one probe in half-open. Use a test clock. Count dependency failures only, exclude RBAC, refusals, invalid input, conflicts and cancellations. Keep probes from masking an open circuit.
- Only retry explicitly safe idempotent reads such as a transient health probe, bounded backoff with jitter within deadline. Never replay generation, tools, writes or partially delivered SSE. No security bypass or external fallback.
- Close upstream streams on cancellation. Cancelling asyncio.to_thread does not stop a running tool. Use bounded execution and track actual worker completion before releasing capacity. Do not claim underlying cancellation without proof. Ensure eventual resource cleanup and prevent duplicate persistence.
- Keep /api/health, /api/status and /api/provider/check semantics. Add a cheap readiness endpoint e.g. /api/ready with per-capability available/degraded/unknown status and documented HTTP semantics for required vs optional dependencies. A reachable model catalogue cannot prove RAG readiness. Distinguish missing index, zero hits and read-file success. No expensive inference in probes.
- Implement deterministic local test doubles for slow response, transient failure, partial SSE then EOF, recovery and absent index. Use test-only dependency overrides or isolated loopback fixture process. No production failure switch, special user prompt, public fault route or arbitrary upstream URL. Provide repeatable local demo commands to trigger and recover a breaker without restarting B6.

## 4. Prometheus, Grafana and alerts

- Add prometheus-client and B6/technical_metrics.py. Expose private /metrics distinct from existing business APIs. Prefer a registry scoped to the app. Keep monitoring local, unrelated to user access. Exclude scrape noise. Use bounded labels and route templates. Never label by UUID, session, raw URL, prompt or exception text.
- Record HTTP count/status and full ASGI duration, in-flight gauge, chat terminal outcomes, admission wait, stage duration, provider failures, timeout/retry/rejection/cancellation totals and breaker state. Add time to first non-empty public delta measured from ingress, distinct from meta, first byte and engine TTFT. Use provider usage only for actual token counts. Never count SSE chunks as tokens. Omit unsupported metrics or show unavailable. Mock output is simulated, sovereign B4 currently returns after run_agent. Keep these distinctions visible.
- Provision Prometheus scraping, Grafana datasource and three reproducible dashboard views under ops/ using repository conventions. Views cover backend performance (RPS, p50/p95/p99, active), orchestration (intent, mode, first content, stage timings, outcomes) and reliability (circuits, timeouts, retries, cancellations). Show HTTP 200 and failed chat side by side. Use consistent seconds and correct histogram bucket aggregation by le. Check all panel queries against actual metrics.
- Provision alert rules for instance down, circuit open and application failures with a meaningful traffic floor. Separate demo timing from default thresholds. Avoid external notifications. Provide a deterministic exercise to observe firing and recovery, ensure the failure lasts longer than scrape and evaluation windows. Validate dashboard JSON, rules and live queries where tooling permits.

## 5. Automated API QA

Use the complete numbered matrix below. Create brique6_platform/qa/api with TypeScript Playwright Test, reusable clients, fixtures, synthetic test data, isolated identity/session setup, scripts, lockfile and HTML/JUnit reports. Keep frontend/tests/workspace.spec.ts intact. Test a running backend, not only mocked HTTP responses. Use Python pytest for deterministic internal state, concurrency and injected clocks. Map every ID to a runnable test or justified existing coverage. Record the test layer, expected outcome, actual status and blockers in a coverage table. Do not inflate counts through duplicate tests. Resolve any discrepancy with real contracts explicitly. Do not weaken tests to make them pass.

For SSE use native fetch + ReadableStream and streaming TextDecoder with the correct session cookie. Parse frames across chunks, CRLF, multi-line data and split UTF-8. Prove progressive delivery with a synchronization barrier that releases the second fragment only after the first is observed. Verify HTTP 200 followed by error without done, no retry or false success. Test disconnect cleanup. Avoid sleep-based assertions. Run local cases 01–55 wherever feasible, with no GPU, external APIs or real credentials. Case 56 must be isolated and disabled unless an explicitly authorized real environment exists. Do not run it here. Additional checks must cover trace privacy, single terminal counter increments and simultaneous request isolation.

## 6. Small, reproducible k6 experiment

Add perf/k6 scripts, README and summary export. Use only a disposable local mock server, enforce loopback and mock mode before sending chat traffic, cap duration and VUs. Initialize valid identities and separate sessions per VU to avoid artificial SQLite conflicts. Use fixed prompts and warm-up, 1/5/10/30 VU profiles and a short recovery scenario. Default to a short smoke test. Run the smoke test if available. Record throughput, p95 total latency, application errors and HTTP errors separately. Inspect SSE terminal content when using buffered HTTP. Never infer first content time from buffered responses. Do not confuse VUs with GPU batch size or simulated throughput with actual GPU performance.

## 7. Reproducibility and jury demo

- Reuse existing Docker and CI manifests where possible. Add a minimal backend mock profile plus optional monitoring profile, private networking, loopback UI bindings, explicit safe build context excluding secrets and private artifacts. Provide runnable commands and an isolated GitHub Actions job for pytest and Playwright API tests with sanitized reports. No production secrets, GPU or paid provider. Validate compose config, build and run if available. Avoid touching unrelated services.
- Write docs/b6-orchestration-demo.md in French. Include the actual file/function map, a Mermaid architecture diagram distinguishing Python imports from network calls, a sequence diagram contrasting JSON and SSE with a failure after HTTP 200, and the breaker state diagram. Show setup, exact commands, observed outputs, cleanup and fallback steps for missing tools. Give a 38-minute outline, not a full speech.
- Demonstrate one request from a multilingual prompt to its UUID, sanitized logs, actual routing profile, SSE response and metric delta. Then demonstrate a partial-stream failure, a circuit opening, fast rejection without new downstream calls, an alert, recovery and the matching Playwright tests. Also show model reachable with RAG degraded. Label all simulations.
- Add a small course table linking the current code to temperature softmax, fertility n/m, theoretical prefill 2Nn/P, memory read bytes/BW, KV bytes/token = L × 2 × Hkv × dh × bytes per element and theoretical throughput 1000 × effective batch / step_ms. Distinguish formulas, measured B6 timings and unobservable B2 internals. No fabricated data.
- Final check: run all available offline suites, inspect git diff --check and status, ensure user changes preserved. Return in French the exact files changed, commands and results with pass/fail/skipped counts, test IDs not covered, URLs and launch/demo commands, limitations requiring B2/B3/B4/B5 or a GPU. Separate implemented, tested and unverified. Finish the implementation rather than stopping after a plan.

## Appendix · Acceptance matrix from the audit

**Convention pour lire la matrice.** `C` = `POST /api/chat` ; `S` = `POST /api/chat/stream` ; `P` = `GET /api/provider/check` ; `H` = `GET /api/health` ; `R` = readiness proposée ; `M` = `/metrics` technique proposé. `Mck` = backend mock avec cookie et session valides sauf indication ; `D` = fournisseur HTTP local contrôlé ; `A` = agent/outils locaux contrôlés ; `V` = service réel volontairement activé. **P0** critique, **P1** important, **P2** complémentaire. Dans la dernière colonne, `—` relève directement du lot Ayoub ; une équipe nommée désigne une frontière à valider ensemble. Le mot *cible* signale une attente après évolution.

| ID | Catégorie / scénario | Précondition et entrée | Résultat attendu | API | Prio | Recouvrement |
| -- | ---------------------------- | ----------------------------------------------------- | ----------------------------------------------------------------------- | ------------- | ---- | ------------ |
| 01 | Vivacité | Mck ; GET | 200, statut sain, aucune inférence | H | P0 | — |
| 02 | État du mode | Mck ; GET `/api/status` | Mode mock et modèle logique cohérents | `/api/status` | P1 | Frontend |
| 03 | Identité requise | Mck sans cookie ; chat valide | 401 avant génération | C | P0 | Sessions |
| 04 | Rôle inconnu | Mck ; rôle non mappé | 403 avant appel fournisseur | C | P0 | RBAC |
| 05 | Session inconnue | Mck ; identifiant inexistant | 404, aucun appel fournisseur | C | P0 | Sessions |
| 06 | Question vide | Mck ; `question=""` | 422 | C | P0 | — |
| 07 | Borne haute | Mck ; 8 001 caractères | 422 | C | P1 | — |
| 08 | Borne admise | Mck ; 8 000 caractères sûrs | Validation acceptée | C | P1 | — |
| 09 | Langue invalide | Mck ; langue hors liste | 422 | C | P1 | — |
| 10 | Budget trop petit | Mck ; `max_tokens=63` | 422 | C | P1 | — |
| 11 | Budget trop grand | Mck ; `max_tokens=4097` | 422 | C | P1 | — |
| 12 | Intention française | Mck ; « écris une fonction » | `fonction` | C | P1 | — |
| 13 | Intention anglaise | Mck ; « write a test » | `tests` selon l’ordre actuel | C | P1 | — |
| 14 | Intention darija | Mck ; « كتب دالة » | `fonction` | C | P1 | B1 |
| 15 | Intention arabizi | Mck ; « jereb » | `tests` | C | P1 | B1 |
| 16 | Priorité de règles | Mck ; « lance les tests » | `agent_outil` | C | P1 | — |
| 17 | Intention explicite | Mck ; intention `tests` et question neutre | Intention imposée conservée | C | P1 | — |
| 18 | Intention par défaut | Mck ; question sans motif | `explication` | C | P1 | — |
| 19 | Réponse JSON | Mck ; question admise | Schéma résultat complet et types corrects | C | P0 | Frontend |
| 20 | Type de contenu | Mck ; flux normal | `text/event-stream`, frames lisibles | S | P0 | Frontend |
| 21 | Ordre des événements | Mck ; flux normal | `meta` initial, `done` terminal unique | S | P0 | Frontend |
| 22 | Progression réelle | D ; deux fragments séparés par une barrière | Premier contenu observable avant libération du second | S | P0 | — |
| 23 | Assemblage | Mck ; plusieurs fragments | Concaténation des `delta` égale à la réponse de fixture | S | P1 | Frontend |
| 24 | Frontières réseau | D ; frames amont fractionnées | Contenu reconstitué sans perte ni duplication | S | P1 | — |
| 25 | Texte multioctet | D ; caractères arabes divisés entre lectures | Texte exact, aucune substitution parasite | S | P1 | Frontend |
| 26 | Garde bloquante | A ; verdict B5 `BLOCKED` contrôlé | `warning`, verdict final bloqué, zéro appel modèle | S | P0 | B5 |
| 27 | Verdict invalide | A ; valeur hors contrat | 503 avant ouverture du flux | S | P0 | B5 |
| 28 | Texte externe sans opt-in | D ; texte hors fixture | 400, aucune émission vers le double | C | P0 | — |
| 29 | Texte externe accepté | D ; opt-in et configuration autorisée | Requête reçue et résultat public rendu | C | P0 | — |
| 30 | Modèle de démo inconnu | D ; modèle hors liste | 400 avant envoi | C | P1 | — |
| 31 | Plafond effectif | D ; demande supérieure au plafond configuré | Payload amont borné | C | P1 | B2 |
| 32 | Contenu privé du fournisseur | D ; fragment privé et fragment public | Seul le contenu public apparaît | S | P0 | — |
| 33 | Authentification amont | D ; HTTP 401 | JSON 502 et cause publique contrôlée | C | P0 | — |
| 34 | Limitation amont | D ; HTTP 429 | JSON 429 suivant le mapping actuel | C | P1 | — |
| 35 | Timeout de lecture | D ; réponse retardée au-delà du délai | JSON 504 ; compteur timeout cible incrémenté | C | P0 | — |
| 36 | Coupure après contenu | D ; un fragment puis EOF | `error`, aucun `done`, aucune seconde génération | S | P0 | Frontend |
| 37 | B4 lit une fonction | A ; décision `lire_fichier` | Outil exécuté avec rôle de session et source rendue | C | P0 | B4/RBAC |
| 38 | RAG réussi | A ; passage connu pour un ticket | Outil réussi, source attendue et réponse étayée | C | P0 | B3/B4 |
| 39 | Index absent | A ; manifeste absent | Statut d’outil en erreur ; cible : cause `index_unavailable` observable | C | P0 | B3 |
| 40 | Recherche sans résultat | A ; recherche valide, zéro passage | Différenciable du cas 39 dans la télémétrie | C | P1 | B3 |
| 41 | Limite agent | A ; décisions successives sans conclusion | Limite respectée, aucun cinquième outil | C | P0 | B4 |
| 42 | Identifiant serveur | Mck ; deux requêtes ; cible | Deux UUID distincts dans les en-têtes | H | P0 | — |
| 43 | Identifiant sur rejet | Mck ; question invalide ; cible | 422 avec `X-Request-ID` | C | P1 | — |
| 44 | Propagation aval | D ; requête normale ; cible | ID réponse = ID reçu par le double | C | P0 | B2 |
| 45 | Corrélation SSE | Mck ; flux ; cible | Même ID dans l’en-tête, `meta` et log terminal | S | P1 | Frontend |
| 46 | Confidentialité des logs | D ; marqueur synthétique unique ; cible | Aucun marqueur ni fragment de contenu dans les logs techniques | C | P0 | B5 |
| 47 | Client déconnecté | A ; annulation après `meta` ; cible | Issue annulée, aucun nouvel outil, ressources récupérées | S | P0 | B4 |
| 48 | Rejeu interdit | A ; outil déjà exécuté puis panne ; cible | Une seule exécution de l’outil | S | P0 | B4 |
| 49 | Retry de lecture | D ; sonde en erreur transitoire puis saine ; cible | Nombre borné de tentatives, succès mesuré | P | P1 | — |
| 50 | Breaker ouvert | D ; seuil de pannes atteint ; cible | Échec rapide, compteur d’appels aval inchangé | C | P0 | — |
| 51 | Demi-ouverture | D ; délai écoulé et arrivées concurrentes ; cible | Nombre borné de sondes, fermeture sur succès | C | P0 | — |
| 52 | Admission saturée | A ; capacité tenue par une barrière ; cible | Rejet contrôlé, sans appel aval supplémentaire | C | P0 | — |
| 53 | Conflit de session | A ; deux demandes sur la même révision | Une seule écriture gagnante ; conflit exposé | C | P0 | Mémoire |
| 54 | Readiness dégradée | A ; modèle disponible mais index absent ; cible | Diagnostic fournisseur sain, recherche dégradée | R | P0 | B3/SRE |
| 55 | Métriques bornées | Mck ; nombreuses sessions de test ; cible | Nombre de séries indépendant du nombre de sessions | M | P1 | — |
| 56 | Intégration réelle opt-in | V ; modèle accessible, index construit, ticket étalon | Outil de recherche réussi, passage cité et `done` | S | P1 | B2/B3/B4 |
