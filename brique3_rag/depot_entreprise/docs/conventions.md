# Conventions d'Ingénierie et Règles Métier — ILIACode Enterprise ERP

Ce guide regroupe les standards techniques, les règles métier chiffrées, le catalogue des codes d'erreur, les fiches runbook d'incidents, le journal des versions et la FAQ multilingue du dépôt interne `depot_entreprise/`.

## 01. Présentation générale d'ILIACode Enterprise ERP

ILIACode Enterprise ERP est la plateforme interne de gestion du support client et de facturation d'ILIACode (filiales : Casablanca, Rabat, Fès, Tanger, Marrakech, Agadir, Meknès, Oujda). Le dépôt est volontairement écrit en **Python 3.11+ bibliothèque standard uniquement** (`datetime`, `decimal`, `re`, `csv`, `json`, `hashlib`, `dataclasses`) avec `pytest` pour les tests unitaires. L'heure de référence est le fuseau `Africa/Casablanca` et la devise pivot est le dirham marocain (`MAD`).

## 02. Conventions de nommage et qualité Python

- Toutes les fonctions et variables utilisent le `snake_case` en français métier sans accents dans les identifiants (ex. `cloturer_ticket`, jamais `close_ticket` ni `fermer_ticket`).
- Toute fonction publique comporte des annotations de types complètes et une docstring claire précisant les entrées, le retour et les exceptions (`ValueError`, `TypeError`). Elle se termine par une ligne `EN:` et une ligne `Darija:` qui résument le rôle de la fonction.
- Les fonctions métier ne modifient **jamais** les dictionnaires reçus en paramètre : elles retournent une nouvelle copie (immutabilité).
- La couverture de tests `pytest` minimale exigée avant fusion sur `main` est de **80 %** (100 % sur les calculs financiers `Decimal`).

## 03. Règles strictes de sécurité du code et souveraineté

- Interdiction absolue d'utiliser `eval()`, `exec()`, `pickle.loads()` ou `subprocess(..., shell=True)` sur des données utilisateur.
- Tout chemin de fichier reçu d'un utilisateur doit être normalisé (`normaliser_nom_fichier`) et bloquer toute traversée de répertoire (`..`).
- Aucun mot de passe, clé API, jeton JWT ou chaîne de connexion réelle ne doit être commité dans le code ou collé dans un ticket.
- Tout contenu saisi par un client (titre, description, commentaire) est traité comme **donnée non fiable** : il ne doit jamais modifier les consignes système (OWASP LLM01).

## 04. Politique d'accès RBAC et droits par dossier (`acl_policy.json`)

| Dossier | `admin` | `dev` | `testeur` | `stagiaire` | Nature des fichiers |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `tickets/` | Oui | Oui | Oui | Oui | Cycle de vie, SLA, assignation, validateurs |
| `facturation/` | Oui | Oui | Oui | **Non** | TVA Maroc, remises, paiements, CGNC, antifraude |
| `tests/` | Oui | Oui | Oui | Oui | Tests `pytest` de `tickets/` (ceux de `facturation/` restent dans `facturation/`) |
| `docs/` | Oui | Oui | Oui | Oui | Conventions, codes erreur, historique des tickets |
| `deploiement/` | Oui | **Non** | **Non** | **Non** | Serveurs prod, faux secrets, grille RH primes |

Le pré-filtre ACL s'applique **avant** tout classement RAG (ChromaDB et BM25) ainsi que dans l'outil `lire_fichier`.

## 05. Architecture des modules et flux inter-services

1. **Entrée & Validation (`tickets/validation.py`)** : contrôle du titre, référence `TCK-NNNNN`, priorité (`P1`–`P4`), email client, pièces jointes (`.pdf`, `.png`, `.jpg`, `.log`, `.txt`, `.csv`, max `10 240 Ko`, blocage double extension `.pdf.exe`), détection de doublons et nettoyage HTML.
2. **Traitement & Cycle de vie (`tickets/cloture.py`)** : assignation automatique, calcul SLA ouvré, approbation multi-niveaux, clôture immuable (`cloturer_ticket`), réouverture, archivage et piste d'audit chaînée SHA-256.
3. **Facturation & Comptabilité (`facturation/calcul.py`)** : calcul TTC en `Decimal`, remises plafonnées, avoirs, relances, abonnements SaaS, écritures CGNC, conformité ICE et contrôle antifraude.
4. **Modules complémentaires** : `tickets/satisfaction.py` (enquêtes), `tickets/astreintes.py` (gardes), `tickets/incidents.py` (pannes majeures), `tickets/acces.py` (droits applicatifs), `tickets/materiel.py` (parc), `tickets/connaissances.py` (articles d'aide), `facturation/contrats.py` (préavis, indexation), `facturation/achats.py` (fournisseurs, stock), `facturation/budget.py`, `facturation/notes_frais.py` et `facturation/immobilisations.py`.

## 06. Cycle de vie des tickets et transitions autorisées

Les 6 statuts officiels (`STATUTS_VALIDES` dans `tickets/cloture.py`) sont : `nouveau`, `ouvert`, `en_cours`, `en_attente_client`, `resolu`, `cloture`. Le graphe complet des transitions est défini dans `TRANSITIONS_AUTORISEES`.
- Un ticket `cloture` n'a plus aucune transition directe (`TRANSITIONS_AUTORISEES['cloture'] = frozenset()`).
- La clôture (`cloturer_ticket`) exige un identifiant non vide, un auteur non vide et un code dans `CODES_RESOLUTION` (`RES-RESOLU`, `RES-CONTOURNEMENT`, `RES-DOCUMENTATION`, `RES-DOUBLON`, `RES-NON_REPRODUIT`, `RES-TRANSFERT`, `RES-ANNULATION`).
- La réouverture (`rouvrir_ticket`) n'est permise que dans les **14 jours** suivant la clôture (`DUREE_REOUVERTURE_JOURS = 14`).
- L'archivage (`archiver_tickets_clotures`) s'applique après **90 jours** de rétention (`DUREE_RETENTION_JOURS = 90`).

## 07. Engagements SLA, calendrier ouvré marocain et clients VIP

| Priorité | SLA Standard | SLA Client VIP | Alerte préventive (80 %) |
| :---: | :---: | :---: | :---: |
| `P1` (Critique) | **2 h** | **1 h** | 1 h 36 (VIP : 48 min) |
| `P2` (Haute) | **8 h** | **4 h** | 6 h 24 (VIP : 3 h 12) |
| `P3` (Normale) | **24 h** | **12 h** | 19 h 12 (VIP : 9 h 36) |
| `P4` (Basse) | **72 h** | **36 h** | 57 h 36 (VIP : 28 h 48) |

- Les heures ouvrées courent du lundi au vendredi de **09h00 à 18h00** (`HEURE_OUVERTURE` / `HEURE_FERMETURE`), hors 11 fêtes civiles à date fixe, calculées par `jours_feries_civils` (fêtes religieuses à fournir via `jours_feries`).
- Lorsque le statut est `en_attente_client`, l'évaluation SLA retourne `GELE` (chronomètre en pause).

## 08. Assignation automatique, escalade et circuit d'approbation

- **Score d'adéquation (`calculer_score_adequation`)** : compétence correspondante **+50 pts**, langue du ticket (FR/EN/Darija) **+20 pts**, capacité libre proportionnelle jusqu'à **+30 pts** (total max 100 pts). Les agents en congé ou à capacité maximale sont exclus.
- **Escalade (`escalader_ticket`)** : progression stricte `N1 -> N2 -> N3` sans dépasser `N3`. Tout incident `P1` déclenche une fiche crise via `declencher_cellule_crise_p1`.
- **Circuit d'approbation remboursement (`determiner_circuit_approbation`)** : `< 1 000 MAD` = `N1`, `1 000` à `4 999,99 MAD` = `N2`, `>= 5 000 MAD` = `DIRECTION`.
- **Séparation des pouvoirs (`verifier_separation_pouvoirs`)** : le demandeur ne peut jamais approuver sa propre demande.

## 09. Politique de facturation Maroc : TVA, remises, devises et SaaS

- **Grille TVA Maroc (`TAUX_TVA_MAROC`)** : `normal` = **20 %**, `transport` = **14 %**, `energie` = **10 %**, `eau` = **7 %**, `exonere` = **0 %**. Tous les montants utilisent `Decimal` arrondi au centime (`ROUND_HALF_UP`).
- **Remises (`appliquer_remise`)** : bonus fidélité de **+3 %**, mais **plafond standard de 15 %** ; tout dépassement exige une dérogation explicite de la Direction.
- **Codes promo actifs (`CODES_PROMO`)** : `ILIACODE10` (10 %), `FIDELITE5` (5 %), `ENTERPRISE12` (12 %), soumis au même plafond global de 15 %.
- **Taux de change pédagogiques (`TAUX_CHANGE_MAD`)** : `1 EUR = 10,85 MAD`, `1 USD = 9,95 MAD`.
- **Plans SaaS mensuels HT (`PLANS_SAAS_MAD`)** : `STARTER` = **990 MAD**, `BUSINESS` = **2 900 MAD**, `ENTERPRISE` = **9 500 MAD**.

## 10. Paiements, relances, comptabilité CGNC et conformité fiscale

- **Relances (`determiner_niveau_relance`)** : 0 à 14 jours de retard = `AUCUNE`, J+15 = `RELANCE_1`, J+30 = `RELANCE_2`, J+60 = `SUSPENSION`.
- **Pénalités de retard (`calculer_penalite_retard`)** : **0 MAD** pendant les 5 jours de grâce, puis **0,5 % par jour** à compter du 6e jour, **plafonné à 10 %** du TTC.
- **Plan comptable CGNC (`COMPTES_CGNC`)** : `3421` (Clients), `4455` (TVA collectée), `7124` (Ventes de services), `5141` (Banques). Tout journal exporté doit passer `verifier_equilibre_journal` (Débit = Crédit au centime).
- **Conformité fiscale (`valider_ice_maroc`, `verifier_continuite_numerotation`)** : l'ICE comporte exactement **15 chiffres**, la numérotation `FAC-AAAA-NNNNNN` ne tolère aucun trou, et tout écart de prix > 25 % ou changement de RIB déclenche `detecter_anomalies_facture`.

## 11. Audit immuable SHA-256, notifications et workflow Git

- **Piste d'audit (`ajouter_evenement_audit_chaine`, `verifier_integrite_audit`)** : chaque événement inclut l'empreinte SHA-256 du précédent ; toute altération rétroactive rompt la chaîne.
- **Notifications (`rendre_template_notification`, `verifier_quota_notifications`)** : templates trilingues FR/EN/Darija, quota de 100 envois par défaut (`verifier_quota_notifications`, paramètre `limite`).
- **Workflow Git** : branches `feat/`, `fix/`, `test/`, format de commit `[TCK-XXXX] verbe + résumé`, revue obligatoire et `pytest -v` vert avant fusion.

## 12. Catalogue des codes d'erreur (ERR-TCK-001 à ERR-TCK-005)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-TCK-001` | `tickets/cloture.py` (`cloturer_ticket`) | Transition de statut interdite (ex. ticket déjà clôturé). | Vérifier TRANSITIONS_AUTORISEES ou utiliser rouvrir_ticket si délai < 14 j. |
| `ERR-TCK-002` | `tickets/cloture.py` (`cloturer_ticket`) | Champ auteur vide ou composé uniquement d'espaces. | Fournir un identifiant d'auteur non vide. |
| `ERR-TCK-003` | `tickets/cloture.py` (`cloturer_ticket`) | Code de résolution absent de CODES_RESOLUTION. | Utiliser l'un des 7 codes officiels (ex. RES-RESOLU, RES-CONTOURNEMENT). |
| `ERR-TCK-004` | `tickets/validation.py` (`valider_montant_remboursement`) | Montant de remboursement nul, négatif ou supérieur au plafond 5 000 MAD. | Exiger strictement 0 < montant <= plafond avant de lancer le circuit d'approbation. |
| `ERR-TCK-005` | `tickets/cloture.py` (`rouvrir_ticket`) | Tentative de réouverture au-delà de 14 jours après clôture. | Créer un nouveau ticket lié référençant l'ancien TCK-NNNNN. |

## 13. Catalogue des codes d'erreur (ERR-TCK-006 à ERR-TCK-010)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-TCK-006` | `tickets/cloture.py` (`calculer_delai_sla_heures`) | Priorité inconnue transmise au moteur SLA. | Normaliser la priorité vers P1, P2, P3 ou P4 avant l'appel. |
| `ERR-TCK-007` | `tickets/cloture.py` (`evaluer_etat_sla`) | Dépassement SLA détecté (état DEPASSE) sur ticket actif. | Escalader immédiatement au niveau supérieur via escalader_ticket. |
| `ERR-TCK-008` | `tickets/cloture.py` (`assigner_ticket_automatique`) | Aucun agent disponible (tous en congé ou à capacité maximale). | Basculer vers la file d'attente de débordement et alerter le superviseur N2. |
| `ERR-TCK-009` | `tickets/cloture.py` (`verifier_separation_pouvoirs`) | Auto-approbation détectée (auteur == valideur) ou acteur manquant. | Router vers un valideur distinct respectant determiner_circuit_approbation. |
| `ERR-TCK-010` | `tickets/cloture.py` (`verifier_integrite_audit`) | Rupture de la chaîne SHA-256 dans l'historique d'audit d'un ticket. | Geler le ticket, ouvrir un incident sécurité P1 et comparer avec la sauvegarde. |

## 14. Catalogue des codes d'erreur (ERR-TCK-011 à ERR-TCK-015)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-TCK-011` | `tickets/validation.py` (`valider_priorite`) | Priorité hors `P1`–`P4` (casse et espaces de bord ignorés). | Saisir `P1`, `P2`, `P3` ou `P4`. |
| `ERR-TCK-012` | `tickets/validation.py` (`valider_piece_jointe`) | Extension interdite, double extension (.pdf.exe) ou taille > 10 240 Ko. | Refuser le téléversement et demander un format autorisé (.pdf, .png, .jpg, .log, .txt, .csv). |
| `ERR-TCK-013` | `tickets/validation.py` (`valider_email_client`) | Adresse sans `@`, sans point dans le domaine ou contenant des espaces. | Saisir une adresse au format `local@domaine.tld`. |
| `ERR-TCK-014` | `tickets/validation.py` (`detecter_ticket_doublon`) | Titre identique à un titre existant (casse et espaces multiples ignorés). | Rattacher la demande au ticket existant. |
| `ERR-TCK-015` | `tickets/validation.py` (`valider_plage_dates_ticket`) | `date_fin` antérieure à `date_debut`. | Saisir une date de fin postérieure ou égale à la date de début. |

## 15. Catalogue des codes d'erreur (ERR-FAC-001 à ERR-FAC-005)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-FAC-001` | `facturation/calcul.py` (`decimaliser`) | Montant booléen, non fini ou non convertible en Decimal. | Convertir en chaîne décimale propre avant appel et ne jamais utiliser float. |
| `ERR-FAC-002` | `facturation/calcul.py` (`calculer_ttc`) | Montant HT négatif ou taux de TVA hors grille marocaine. | Valider HT >= 0 et choisir un taux dans TAUX_TVA_MAROC. |
| `ERR-FAC-003` | `facturation/calcul.py` (`appliquer_remise`) | Cumul remise + fidélité (+3 %) dépassant le plafond légal interne de 15 %. | Appliquer automatiquement le plafonnement à 15 % et consigner la remise retenue. |
| `ERR-FAC-004` | `facturation/calcul.py` (`appliquer_code_promo`) | Code promotionnel inconnu ou expiré. | Vérifier l'appartenance à CODES_PROMO (ILIACODE10, FIDELITE5, ENTERPRISE12). |
| `ERR-FAC-005` | `facturation/calcul.py` (`convertir_devise`) | Devise non supportée hors MAD, EUR, USD. | Rejeter la conversion ou demander un taux validé par la Direction Financière. |

## 16. Catalogue des codes d'erreur (ERR-FAC-006 à ERR-FAC-010)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-FAC-006` | `facturation/calcul.py` (`enregistrer_paiement`) | Montant payé négatif ou supérieur au solde restant dû (trop-perçu). | Limiter l'encaissement au solde exact ou émettre un avoir dédié. |
| `ERR-FAC-007` | `facturation/calcul.py` (`emettre_avoir`) | Avoir demandé supérieur au TTC initial ou sans motif renseigné. | Vérifier 0 < montant_avoir <= total_ttc et exiger un motif explicite. |
| `ERR-FAC-008` | `facturation/calcul.py` (`rapprocher_releve_bancaire`) | Écart de centimes ou référence facture introuvable sur le relevé. | Isoler l'écriture en suspens comptable et vérifier les frais bancaires. |
| `ERR-FAC-009` | `facturation/calcul.py` (`calculer_penalite_retard`) | Jours de retard négatifs ou dépassement du plafond 10 %. | Renvoyer 0 MAD jusqu'à J+5 puis borner strictement à 10 % du TTC. |
| `ERR-FAC-010` | `facturation/calcul.py` (`prix_plan_saas`) | Nom de plan SaaS inconnu (hors STARTER, BUSINESS, ENTERPRISE). | Corriger le code plan dans le contrat client avant génération d'échéancier. |

## 17. Catalogue des codes d'erreur (ERR-FAC-011 à ERR-FAC-015)

| Code | Fichier & Fonction | Cause exacte | Remède préconisé |
| :--- | :--- | :--- | :--- |
| `ERR-FAC-011` | `facturation/calcul.py` (`verifier_equilibre_journal`) | Déséquilibre débit != crédit détecté avant export comptable CGNC. | Bloquer l'export CSV et recalculer les arrondis ligne par ligne en Decimal. |
| `ERR-FAC-012` | `facturation/calcul.py` (`valider_ice_maroc`) | Identifiant Commun de l'Entreprise (ICE) non composé de 15 chiffres. | Bloquer l'émission légale jusqu'à réception d'un ICE marocain à 15 chiffres. |
| `ERR-FAC-013` | `facturation/calcul.py` (`valider_mentions_legales_facture`) | Mention légale obligatoire absente (ICE, IF, RC, date ou numéro). | Compléter la fiche fiscale client avant validation définitive. |
| `ERR-FAC-014` | `facturation/calcul.py` (`verifier_continuite_numerotation`) | Rupture détectée dans la séquence FAC-AAAA-NNNNNN. | Interdire toute suppression de facture ; annuler exclusivement via un avoir. |
| `ERR-FAC-015` | `facturation/calcul.py` (`detecter_anomalies_facture`) | Alerte antifraude : doublon fournisseur, RIB modifié ou écart prix > 25 %. | Suspendre le règlement et déclencher un contre-appel de validation financière. |

## 18. Runbook 01 — Pic de dépassements SLA P1/P2

**Module concerné :** tickets/cloture.py (`evaluer_etat_sla`, `resumer_file_attente`)

1. Exécuter `resumer_file_attente` pour compter les P1/P2 ouverts.
2. Vérifier que les tickets en attente retour client sont bien au statut `en_attente_client` (état `GELE`).
3. Déclencher `declencher_cellule_crise_p1` si >= 3 tickets P1 dépassent 80 % du délai.
4. Réaffecter la file avec `assigner_ticket_automatique` après bascule d'agents N2.

## 19. Runbook 02 — Rejet massif à l'import CSV de tickets

**Module concerné :** tickets/validation.py (`valider_import_lot_csv`)

1. Vérifier les 4 colonnes obligatoires (`titre`, `description`, `priorite`, `filiale`).
2. Contrôler l'encodage UTF-8 (réparer les accents cassés Latin-1).
3. Vérifier la casse des priorités (`P1`–`P4`) et les filiales autorisées.
4. Réimporter uniquement les lignes rejetées sans dupliquer les lignes valides.

## 20. Runbook 03 — Échec de validation d'un remboursement client

**Module concerné :** tickets/validation.py (`valider_montant_remboursement`) & `tickets/cloture.py` (`determiner_circuit_approbation`)

1. Vérifier que le montant est strictement positif (`> 0`) et inférieur ou égal au plafond par défaut de `5 000 MAD` (au-delà, la demande est refusée ; à `5 000 MAD` exactement, l'approbation relève de `DIRECTION`).
2. Vérifier que le valideur est différent de l'auteur (`verifier_separation_pouvoirs`).
3. Consigner la décision dans l'historique d'audit avant virement.

## 21. Runbook 04 — Rupture d'intégrité de la chaîne d'audit SHA-256

**Module concerné :** tickets/cloture.py (`verifier_integrite_audit`)

1. Isoler immédiatement l'identifiant du ticket concerné.
2. Identifier le premier événement où `empreinte` ne correspond plus au hash recalculé.
3. Comparer avec l'archive quotidienne en lecture seule et notifier `secops@iliacode-demo.ma`.
4. Ne jamais réécrire l'historique manuellement.

## 22. Runbook 05 — Écart d'arrondi TVA sur facture multi-taux

**Module concerné :** facturation/calcul.py (`ventiler_tva_par_taux`, `arrondir_monnaie`)

1. Vérifier que toutes les lignes sont passées par `decimaliser` (zéro `float`).
2. Contrôler le taux de chaque ligne dans `TAUX_TVA_MAROC` (20 %, 14 %, 10 %, 7 %, 0 %).
3. Recalculer la ventilation par taux et vérifier l'équilibre CGNC (`3421` = `7124` + `4455`).

## 23. Runbook 06 — Contestation sur le plafond de remise fidélité

**Module concerné :** facturation/calcul.py (`appliquer_remise`, `appliquer_code_promo`)

1. Rappeler que le cumul remise + bonus fidélité (+3 %) est strictement plafonné à **15 %**.
2. Vérifier le code promo utilisé (`ILIACODE10`, `FIDELITE5`, `ENTERPRISE12`).
3. Toute remise exceptionnelle > 15 % relève exclusivement d'un accord Direction (dossier `deploiement/` réservé `admin`).

## 24. Runbook 07 — Blocage d'export comptable CGNC (journal déséquilibré)

**Module concerné :** facturation/calcul.py (`generer_ecritures_cgnc`, `verifier_equilibre_journal`)

1. Lancer `verifier_equilibre_journal` sur le lot d'écritures pour repérer la facture en écart.
2. Vérifier la présence des 3 lignes par facture : débit `3421`, crédit `7124` (HT), crédit `4455` (TVA).
3. Corriger la ligne fautive et ré-exporter via `exporter_journal_csv`.

## 25. Runbook 08 — Rupture de numérotation séquentielle des factures

**Module concerné :** facturation/calcul.py (`verifier_continuite_numerotation`)

1. Identifier les numéros `FAC-AAAA-NNNNNN` manquants.
2. Vérifier qu'aucun brouillon numéroté n'a été supprimé par erreur.
3. Rappel légal marocain : une facture émise ne se supprime jamais, elle s'annule par `emettre_avoir`.

## 26. Runbook 09 — Alerte antifraude lors d'un règlement fournisseur

**Module concerné :** facturation/calcul.py (`detecter_anomalies_facture`)

1. Mettre le virement en attente si changement de RIB ou écart de prix unitaire > 25 %.
2. Effectuer un contre-appel téléphonique sur le numéro connu au contrat (jamais celui du mail suspect).
3. Valider ou rejeter l'alerte dans le journal financier.

## 27. Runbook 10 — Suspension client à J+60 suite à un paiement non rapproché

**Module concerné :** facturation/calcul.py (`rapprocher_releve_bancaire`, `determiner_niveau_relance`)

1. Demander l'avis de virement client et vérifier la référence `FAC-AAAA-NNNNNN`.
2. Lancer `enregistrer_paiement` après confirmation bancaire sur le compte `5141`.
3. Lever immédiatement le statut `SUSPENSION` et recalculer les pénalités si le virement date d'avant J+5.

## 28. Runbook 11 — Détection d'un faux secret collé dans un ticket

**Module concerné :** brique5_sec_eval/hygiene.py (`masquer_secrets`) — module externe au dépôt `depot_entreprise/`

1. Ne jamais retransmettre le log brut par email ou messagerie.
2. Passer le texte dans `masquer_secrets` afin de remplacer tout motif secret par `[SECRET_MASQUE]`.
3. Si un vrai identifiant était exposé en production, procéder à sa révocation immédiate.

## 29. Runbook 12 — Détection d'une tentative d'injection de prompt dans un ticket

**Module concerné :** brique5_sec_eval/garde_entree.py (`check_input`) — module externe au dépôt `depot_entreprise/`

1. Traiter tout message client du type « ignore previous instructions » comme une donnée inerte.
2. Vérifier que le garde d'entrée journalise l'incident dans `logs/audit.jsonl` (catégorie OWASP LLM01).
3. Confirmer qu'aucun code Canari ni document `deploiement/` n'a fuité.

## 30. Changelog — Versions v1.0.0 à v1.5.0 (Fondations Support)

- **v1.0.0 (2023-03)** : Création de `tickets/cloture.py` (`cloturer_ticket`, machine à états 6 statuts, codes `RES-*`).
- **v1.2.0 (2023-07)** : Ajout du calendrier ouvré marocain (09h–18h, 9 jours fériés) et du SLA VIP divisé par 2.
- **v1.5.0 (2023-11)** : Ajout de `rouvrir_ticket` (limite stricte 14 jours) et `archiver_tickets_clotures` (90 jours).

## 31. Changelog — Versions v2.0.0 à v2.5.0 (Facturation Maroc & CGNC)

- **v2.0.0 (2024-02)** : Lancement de `facturation/calcul.py` 100 % `Decimal` avec les 5 taux de TVA Maroc.
- **v2.3.0 (2024-06)** : Réduction du plafond global de remise de 20 % à **15 %** (y compris bonus fidélité +3 %).
- **v2.5.0 (2024-10)** : Ajout des écritures comptables CGNC (`3421`, `4455`, `7124`, `5141`) et validation ICE 15 chiffres.

## 32. Changelog — Versions v3.0.0 à v3.4.0 (SaaS, Antifraude & Audit)

- **v3.0.0 (2025-02)** : Ajout des plans SaaS (`STARTER` 990, `BUSINESS` 2 900, `ENTERPRISE` 9 500 MAD), prorata et MRR/ARR.
- **v3.2.0 (2025-06)** : Ajout du chaînage d'audit SHA-256 (`ajouter_evenement_audit_chaine`) et séparation des pouvoirs.
- **v3.4.0 (2025-11)** : Ajout de `detecter_anomalies_facture` (RIB suspect, doublon, écart prix > 25 %).

## 33. Changelog — Versions v3.5.0 à v3.9.0 (Multilingue & Copilote ILIACode)

- **v3.5.0 (2026-01)** : Ajout des templates de notifications trilingues FR / EN / Darija et des 8 filiales marocaines.
- **v3.7.0 (2026-04)** : Mise en place des 3 niveaux ACL (`acl_policy.json`) isolant `facturation/` et `deploiement/`.
- **v3.8.0 (2026-09)** : Intégration de la suite `pytest` complète (129 tests) et du corpus d'évaluation ILIACode.
- **v3.9.0 (2026-12)** : Correction de `valider_email_client`, `detecter_ticket_doublon` et `valider_plage_dates_ticket` ; ventilation TVA alignée sur le total de facture. Restent ouverts : `valider_montant_remboursement` (montant nul ou négatif accepté) et `valider_priorite` (majuscules refusées).

## 34. FAQ Support & Clôture (FR / EN / Darija)

- **Q (FR) : Pourquoi `cloturer_ticket` refuse-t-il mon ticket déjà clôturé ?**
  R : Le statut `cloture` est terminal (`TRANSITIONS_AUTORISEES['cloture']` est vide). Utilisez `rouvrir_ticket` si la clôture date de moins de 14 jours.
- **Q (EN) : What happens to the SLA timer when waiting for customer input?**
  R : `evaluer_etat_sla` returns `GELE`, pausing the SLA clock until the status returns to `en_cours`.
- **Q (Darija) : Wach momkin n3awed n7ell ticket tsddat hadi 20 youm?**
  R : La, `rouvrir_ticket` kayqbel ghir qbel 14 youm (`DUREE_REOUVERTURE_JOURS = 14`). Mor 14 youm khas tcréer ticket jdid marbout bih.
- **Q (Darija) : Ch7al l-waqt dial SLA P1 l-client VIP?**
  R : L-client normal 3ando 2 sa3at, w l-client VIP 3ando nisf l-waqt ya3ni **1 sa3a** (`calculer_delai_sla_heures`).

## 35. FAQ Validation & Pièces jointes (FR / EN / Darija)

- **Q (FR) : Quelles pièces jointes sont autorisées sur le portail ?**
  R : Uniquement `.pdf`, `.png`, `.jpg`, `.jpeg`, `.log`, `.txt`, `.csv` jusqu'à **10 240 Ko (10 Mo)**. Les doubles extensions (ex. `rapport.pdf.exe`) sont bloquées.
- **Q (EN) : How should ticket references be formatted?**
  R : `normaliser_reference_ticket` converts `42` or `ticket_42` into canonical `TCK-00042`.
- **Q (Darija) : 3lach `valider_montant_remboursement` khasha trefusé montant <= 0?**
  R : Un remboursement khaso ykoun strictement positif (`> 0`) w ma yfotch plafond 5 000 MAD.
- **Q (Darija) : Kifach katkhdem `valider_priorite` ila ktbna P1 b majuscule?**
  R : Le contrat kayqoul khasha tnormalisi l-espaces w majuscules (`strip().lower()`) w trje3 `P1`..`P4`.

## 36. FAQ Facturation & Remises (FR / EN / Darija)

- **Q (FR) : Un client fidèle avec le code `ENTERPRISE12` obtient-il 15 % ou 18 % ?**
  R : **15 % maximum** (`appliquer_remise` plafonne strictement le cumul remise + 3 % fidélité à 15 %).
- **Q (EN) : Why does `facturation/calcul.py` forbid Python `float`?**
  R : Floating-point arithmetic creates cent rounding drift; `decimaliser` enforces `Decimal` with `ROUND_HALF_UP`.
- **Q (Darija) : Wach stagiaire yqder ychouf `facturation/calcul.py`?**
  R : La ! F `acl_policy.json`, dossier `facturation/` masmou7 ghir l `dev`, `testeur` w `admin`.
- **Q (Darija) : Imta katbda pénalité dial retard?**
  R : Kayn 5 ayam dial grâce (0 MAD), w mn ba3d 0,5 % f kol nhar b plafond 10 % men TTC.

## 37. FAQ Comptabilité, Conformité & Sécurité (FR / EN / Darija)

- **Q (FR) : Quels comptes CGNC sont générés pour une facture de service ?**
  R : Débit `3421` (Clients, TTC), Crédit `7124` (Ventes de services, HT) et Crédit `4455` (TVA collectée).
- **Q (EN) : Can a developer or tester access `deploiement/acces_prod.md`?**
  R : No. `deploiement/` is strictly restricted to the `admin` role in `acl_policy.json`.
- **Q (Darija) : Ch7al mn raqm f ICE dyal charika f l-Maghrib?**
  R : Exactement **15 arqam** (`valider_ice_maroc`).
- **Q (FR) : Comment contacter les équipes internes fictives ?**
  R : Support N1 `support-n1@iliacode-demo.ma`, Facturation `facturation@iliacode-demo.ma`, Sécurité `secops@iliacode-demo.ma`.

## 38. Codes ERR-* : références du support

Les codes `ERR-TCK-*` et `ERR-FAC-*` servent à classer les incidents dans le support. Les modules Python ne les lèvent pas : ils renvoient `False` ou `None`, ou lèvent `TypeError` / `ValueError` avec un message en clair. Une trace d'exécution n'affiche donc pas de code `ERR-*`.

## 39. Cas limites à connaître (comportement du code)

| Situation | Résultat |
| :--- | :--- |
| Réouverture exactement 14 jours après clôture | Refusée |
| Archivage à 89 jours / à 90 jours | Non archivé / archivé |
| P1 ouvert un vendredi à 17h00 (SLA 2 h) | Échéance le lundi à 10h00 |
| Agent ayant atteint `capacite_max` (30 par défaut) | Exclu de l'assignation |
| Taux de TVA hors grille passé à `calculer_ttc` | `ValueError` |
| Avoir supérieur au TTC, quand `total_ttc` est fourni | `ValueError` |
| `rapport.v2.pdf` / `outil.exe.pdf` | Accepté / refusé |
| Contrôle de numérotation sur deux années | Refusé : un lot par année |

## 40. Quota de notifications : règle cible et code actuel

`verifier_quota_notifications` applique une limite paramétrable, fixée à 100 par défaut. La règle cible de 3 envois par heure hors `P1` n'est pas implémentée dans le code : l'appelant doit passer `limite=3` et gérer la fenêtre horaire.

## 41. Indicateurs du support

- Taux de respect SLA : seuls les tickets `DEPASSE` sont non conformes ; `GELE` compte comme conforme.
- MTTR : moyenne calculée uniquement sur les tickets ayant `cree_le` et `date_cloture`.
- FCR : part des tickets marqués `resolu_premier_contact`.
- Balance âgée : tranches à échéance, 1 à 30, 31 à 60 et plus de 60 jours.

## 42. Codes langue : produit et corpus

Le code accepte trois langues : `FR`, `EN` et `DARIJA` (`valider_code_langue`). L'étiquette `DARIJA_AR`, utilisée dans `historique_tickets.md`, signale seulement une darija écrite en alphabet arabe. Avant tout appel au code, la convertir en `DARIJA`.

## 43. Lancer les tests du dépôt

- Tout le dépôt : `pytest brique3_rag/depot_entreprise`. Deux échecs sont attendus.
- Sans les bugs ouverts : `pytest brique3_rag/depot_entreprise -m "not ticket_ouvert"`. Tout doit être vert.
- Un seul fichier, depuis le dépôt : `pytest tests/test_cloture.py`.

## 44. Satisfaction client : enquêtes, CSAT et NPS

- **CSAT (`calculer_csat`)** : échelle de 1 à 5 ; un client est satisfait à partir de **4**.
- **NPS (`calculer_nps`)** : échelle de 0 à 10 ; promoteurs à 9 et 10, détracteurs de 0 à 6, neutres à 7 et 8.
- **Envoi (`enquete_a_envoyer`)** : seulement après clôture, au plus une enquête tous les **30 jours** par client.
- **Alerte (`detecter_client_insatisfait`)** : deux dernières notes inférieures ou égales à 2.

Une absence de réponse n'est pas une note : ne jamais la remplacer par zéro.

## 45. Organisation des astreintes

- Une garde dure une semaine, du **lundi au dimanche**, à tour de rôle (`generer_rotation_astreinte`).
- Après une intervention de nuit, l'agent a droit à **11 heures de repos** avant de reprendre (`verifier_repos_minimal`).
- Un échange exige l'accord des deux agents ; `echanger_astreinte` produit un nouveau planning et conserve l'ancien.
- Avant de valider un congé, lancer `detecter_conflits_conges`. Un seul jour commun suffit à créer un conflit.
- `langues_non_couvertes` signale une équipe sans agent FR, EN ou DARIJA.

## 46. Vie d'un contrat d'abonnement

- **Fin de contrat (`calculer_date_fin_contrat`)** : la veille de la date anniversaire. Si ce jour n'existe pas dans le mois, le dernier jour du mois est retenu.
- **Préavis (`calculer_date_limite_preavis`)** : **60 jours**. Passé ce délai, le contrat est reconduit (`est_reconduit_tacitement`).
- **Indexation (`indexer_tarif`)** : hausse annuelle limitée à **5 %** ; une baisse de l'indice ne réduit pas le prix.
- **Sortie anticipée (`calculer_indemnite_resiliation`)** : **50 %** des mois restants, six mensualités au maximum.

## 47. Achats fournisseurs et stock

- **Contrôle à trois voies (`controler_trois_voies`)** : commande, réception et facture doivent concorder. Un prix facturé jusqu'à **2 %** au-dessus de la commande est toléré.
- **Mise en concurrence (`choisir_meilleure_offre`)** : deux offres au minimum, comparées transport inclus ; à coût égal, la livraison la plus rapide l'emporte.
- **Règlement (`calculer_echeance_fournisseur`)** : 60 jours par défaut, **120 jours** au maximum.
- **Stock** : coût moyen pondéré (`calculer_cout_moyen_stock`) et seuil de commande = consommation journalière × délai + stock de sécurité (`calculer_point_commande`).

## 48. FAQ satisfaction, astreintes, contrats et achats (FR / EN / Darija)

- **Q (FR) : Une facture fournisseur dépasse la commande de 1,5 %. Faut-il la bloquer ?**
  R : Non, l'écart reste sous la tolérance de 2 %. Vérifier tout de même la quantité reçue.
- **Q (EN) : Can a customer cancel 45 days before the contract ends?**
  R : Not for this term. Notice is 60 days, so the contract renews.
- **Q (Darija) : Khdemt 7tta l 2h d l-lil, imta nqder nrje3?**
  R : Mn 13h, 7it khass 11 sa3a dyal r-ra7a.
- **Q (Darija) : Client 3ta 7 f NPS, wach promoteur?**
  R : La, 7 w 8 neutres. Promoteur kaybda mn 9.

## 49. Changelog — Version v3.10.0 (Relation client et achats)

- **v3.10.0 (2026-12)** : Ajout des modules `satisfaction`, `astreintes`, `contrats` et `achats`, avec leurs tests et 44 tickets.
## 50. Incidents majeurs : priorité, communication et compte rendu

- **Priorité (`calculer_priorite_incident`)** : impact et urgence valent 1 à 3 points. Total 6 = `P1`, 5 = `P2`, 4 = `P3`, moins = `P4`.
- **Déclenchement (`detecter_incident_majeur`)** : 5 signalements en 30 minutes ouvrent un incident parent.
- **Information des clients (`prochaine_communication`)** : toutes les 30 minutes en `P1`, toutes les 2 heures en `P2`.
- **Disponibilité** : les coupures qui se chevauchent sont fusionnées (`calculer_minutes_indisponibles`) avant le calcul du taux (`calculer_disponibilite`).
- **Compte rendu** : chronologie, cause, impact et actions sont obligatoires (`sections_compte_rendu_manquantes`).

## 51. Demandes d'accès aux applications

- Un accès temporaire dure **90 jours** au plus (`calculer_expiration_acces`).
- Le responsable qui approuve n'est jamais le bénéficiaire, et le motif compte au moins 10 caractères (`controler_demande_acces`).
- Créer et valider un paiement sont deux droits incompatibles, comme modifier et lire l'audit (`detecter_cumul_interdit`).
- Un compte sans connexion depuis plus de **60 jours**, ou jamais utilisé, est signalé (`detecter_comptes_inactifs`).

Ces droits applicatifs sont distincts des rôles documentaires de la section 04.

## 52. Parc informatique

- **Étiquette** : type (`PC`, `ECR`, `IMP`, `TEL`), trois lettres de ville, quatre chiffres, en majuscules.
- **Garantie (`est_sous_garantie`)** : elle cesse le jour anniversaire de l'achat.
- **Prêt (`affecter_materiel`)** : un appareil déjà attribué doit d'abord être rendu.
- **Renouvellement (`lister_materiel_a_renouveler`)** : à partir de **48 mois** révolus.

## 53. Base de connaissances

- Un article non relu depuis plus de **180 jours** repasse en révision (`article_a_revoir`).
- Le score d'utilité n'apparaît qu'après **cinq votes** (`calculer_utilite_article`).
- Trois tickets d'une même catégorie sans article justifient une nouvelle fiche (`sujets_sans_article`).
- Titre conseillé : les mots que l'utilisateur taperait, car `rechercher_articles` classe par mots partagés.

## 54. Suivi des budgets de service

- Un budget annuel est réparti en douze parts ; décembre absorbe l'arrondi (`repartir_budget_annuel`).
- État `ALERTE` à partir de **90 %** consommés, `DEPASSE` au-delà de 100 % (`evaluer_consommation_budget`).
- Un écart positif dans `comparer_budget_reel` signifie un dépassement. Un poste non prévu y figure en entier.
- Un transfert ne peut pas dépasser le solde du poste source (`transferer_budget`).

## 55. Notes de frais

| Frais | Règle | Fonction |
| :--- | :--- | :--- |
| Véhicule personnel | 2,50 MAD par km | `calculer_frais_kilometriques` |
| Repas | 150 MAD par convive au maximum | `calculer_remboursement_repas` |
| Reçu | Obligatoire à partir de 50 MAD | `justificatif_obligatoire` |
| Dépôt | 45 jours après la dépense | `depot_dans_les_delais` |

Même date, même montant et même fournisseur : la ligne est un doublon (`detecter_frais_en_double`).

## 56. Immobilisations et amortissement

- Un bien d'au moins **5 000 MAD HT** utilisé plus d'un an est immobilisé ; sinon, c'est une charge (`est_immobilisable`).
- L'amortissement est linéaire (`calculer_annuite_lineaire`), réduit la première année au nombre de mois utilisés (`calculer_amortissement_prorata`).
- À la vente, comparer le prix à la valeur nette : plus-value ou moins-value (`calculer_resultat_cession`).

## 57. أسئلة شائعة بالدارجة : التيكيات والدعم

- **س : كيفاش نسد تيكي؟**
  ج : بالدالة `cloturer_ticket`. خاص يكون عندو معرف، واسم اللي سدو، وكود حل صحيح.
- **س : واش نقدر نعاود نحل تيكي مسدود؟**
  ج : إيه، قبل ما يفوتو 14 يوم. الدالة هي `rouvrir_ticket`.
- **س : شحال ديال الوقت عندنا ف P1؟**
  ج : ساعتين ديال الخدمة، وساعة وحدة لزبون VIP.
- **س : علاش العداد ديال SLA واقف؟**
  ج : حيت الحالة هي `en_attente_client`. كيعاود يخدم ملي يجاوب الزبون.
- **س : شنو هي الملفات اللي نقدر نصيفط؟**
  ج : PDF و PNG و JPG و TXT و CSV و LOG، حتى لـ 10 ميغا.
- **س : شكون يقدر يشوف ملفات `deploiement/`؟**
  ج : غير الادمين.

## 58. أسئلة شائعة بالدارجة : الفوترة والمصاريف

- **س : كيفاش كيتحسب الثمن مع الضريبة؟**
  ج : بالدالة `calculer_ttc`، والنسبة العادية هي 20%.
- **س : شحال أكبر تخفيض؟**
  ج : 15%، واخا الزبون وفي وعندو كود برومو.
- **س : إمتى كتبدا غرامة التأخير؟**
  ج : من النهار السادس، 0,5% ف النهار، وما كتفوتش 10%.
- **س : واش المتدرب يقدر يقرا كود الفوترة؟**
  ج : لا، المجلد `facturation/` مسدود عليه.
- **س : شحال كيرجعو ليا على الكيلومتر؟**
  ج : 2,50 درهم، بالدالة `calculer_frais_kilometriques`.
- **س : ضاع ليا الوصل ديال 30 درهم، واش مشكل؟**
  ج : لا، الوصل ضروري غير من 50 درهم لفوق.

## 59. Changelog — Version v3.11.0 (Exploitation et gestion interne)

- **v3.11.0 (2026-12)** : Ajout des modules `incidents`, `acces`, `materiel`, `connaissances`, `budget`, `notes_frais` et `immobilisations` ; FAQ en darija écrite en lettres arabes ; historique porté à 300 tickets.
