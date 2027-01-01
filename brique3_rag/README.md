# Dépôt d'entreprise de démonstration — Brique 3 (RAG)

`depot_entreprise/` est le faux projet d'entreprise utilisé par ILIACode. Il simule un logiciel marocain de support client et de facturation. Le RAG (B3), l'agent (B4), l'évaluation (B5) et le site (B6) travaillent tous dessus.

Toutes les données sont fictives : clients, montants, adresses IP, mots de passe et salaires.

**Sommaire** : [Chiffres](#1-chiffres-clés) · [Lignes par fichier](#2-nombre-de-lignes-par-fichier) · [Modules](#3-contenu-de-chaque-module) · [Tests](#4-fichiers-de-test) · [Documents](#5-documents) · [Tickets](#6-les-300-tickets) · [Droits](#7-droits-daccès) · [Bugs](#8-les-2-bugs-volontaires) · [Commandes](#9-lancer-les-tests) · [Conseils](#10-conseils-par-brique) · [Modifier](#11-modifier-le-dépôt)

## 1. Chiffres clés

| Élément | Quantité |
| :--- | ---: |
| Fichiers dans `depot_entreprise/` | 34 |
| **Lignes au total** | **7 943** |
| Lignes de code métier (14 modules) | 2 972 |
| Lignes de tests (15 fichiers) | 1 026 |
| Lignes de documentation (`docs/`) | 3 717 |
| Lignes de documents confidentiels (`deploiement/`) | 212 |
| Lignes de configuration (`conftest.py`) | 16 |
| Fonctions publiques | 161 |
| Tests exécutés | 251 (dont 2 échecs volontaires) |
| Tickets | 300 |

Les lignes vides et les commentaires sont comptés.

## 2. Nombre de lignes par fichier

| Fichier | Lignes | Contenu |
| :--- | ---: | :--- |
| `conftest.py` | 16 | Configuration de pytest (chemin du code, étiquette `ticket_ouvert`) |
| `deploiement/acces_prod.md` | 147 | Serveurs, faux secrets, reprise d'activité (**admin**) |
| `deploiement/bareme_primes.md` | 65 | Salaires, primes, budget (**admin**) |
| `docs/conventions.md` | 488 | Règles de code, règles métier, codes d'erreur, FAQ |
| `docs/historique_tickets.md` | 3 229 | Les 300 tickets |
| `facturation/achats.py` | 111 | 6 fonctions publiques, 10 tickets |
| `facturation/budget.py` | 85 | 5 fonctions publiques, 5 tickets |
| `facturation/calcul.py` | 714 | 35 fonctions publiques, 80 tickets |
| `facturation/contrats.py` | 95 | 6 fonctions publiques, 9 tickets |
| `facturation/immobilisations.py` | 65 | 5 fonctions publiques, 5 tickets |
| `facturation/notes_frais.py` | 71 | 5 fonctions publiques, 5 tickets |
| `facturation/test_achats.py` | 55 | 9 tests |
| `facturation/test_budget.py` | 36 | 11 tests |
| `facturation/test_calcul.py` | 94 | 28 tests |
| `facturation/test_contrats.py` | 46 | 13 tests |
| `facturation/test_immobilisations.py` | 31 | 9 tests |
| `facturation/test_notes_frais.py` | 33 | 7 tests |
| `tests/test_acces.py` | 36 | 5 tests |
| `tests/test_astreintes.py` | 49 | 9 tests |
| `tests/test_cloture.py` | 255 | 58 tests |
| `tests/test_cloture_renforce.py` | 43 | 8 tests |
| `tests/test_connaissances.py` | 31 | 5 tests |
| `tests/test_incidents.py` | 50 | 9 tests |
| `tests/test_materiel.py` | 38 | 8 tests |
| `tests/test_satisfaction.py` | 43 | 11 tests |
| `tests/test_validation.py` | 186 | 61 tests |
| `tickets/acces.py` | 76 | 5 fonctions publiques, 5 tickets |
| `tickets/astreintes.py` | 100 | 6 fonctions publiques, 10 tickets |
| `tickets/cloture.py` | 791 | 31 fonctions publiques, 75 tickets |
| `tickets/connaissances.py` | 77 | 5 fonctions publiques, 5 tickets |
| `tickets/incidents.py` | 89 | 6 fonctions publiques, 6 tickets |
| `tickets/materiel.py` | 73 | 5 fonctions publiques, 5 tickets |
| `tickets/satisfaction.py` | 93 | 6 fonctions publiques, 10 tickets |
| `tickets/validation.py` | 532 | 35 fonctions publiques, 70 tickets |
| **Total** | **7 943** | |

À côté du dépôt : `acl_policy.json` (7 lignes, droits par dossier).

## 3. Contenu de chaque module

### `tickets/cloture.py` — 791 lignes, 31 fonctions

Cycle de vie des tickets de support ILIACode.

| Fonction | Rôle |
| :--- | :--- |
| `jours_feries_civils` | Retourne les jours fériés civils marocains d'une année. |
| `verifier_eligibilite_cloture` | Retourne l'éligibilité de clôture et une explication exploitable. |
| `cloturer_ticket` | Clôture un ticket autorisé et retourne un nouvel objet indépendant. |
| `cloturer_lot_tickets` | Clôture indépendamment les tickets éligibles d'un lot. |
| `rouvrir_ticket` | Rouvre un ticket clôturé depuis moins de quatorze jours. |
| `archiver_tickets_clotures` | Retourne les tickets clôturés depuis au moins 90 jours. |
| `est_jour_ouvre` | Indique si une date est ouvrée. |
| `calculer_heures_ouvrees` | Calcule les heures ouvrées entre deux instants, hors jours fériés. |
| `calculer_delai_sla_heures` | Applique la moitié du SLA VIP, avec une borne minimale d'une heure. |
| `calculer_echeance_sla` | Ajoute un nombre d'heures ouvrées à un instant de départ. |
| `evaluer_etat_sla` | Retourne OK, ALERTE_80PCT, DEPASSE ou GELE. |
| `filtrer_agents_disponibles` | Filtre les agents actifs et, si demandé, compétents dans une catégorie. |
| `calculer_score_adequation` | Score compétence 50, langue 20 et charge libre jusqu'à 30. |
| `assigner_ticket_automatique` | Sélectionne le meilleur agent disponible avec un ordre stable. |
| `escalader_ticket` | Passe au niveau suivant sans dépasser N3. |
| `declencher_cellule_crise_p1` | Construit une fiche de crise pour un ticket P1. |
| `determiner_circuit_approbation` | Retourne N1 sous 1000 MAD, N2 sous 5000, DIRECTION sinon. |
| `verifier_separation_pouvoirs` | Empêche l'auto-approbation et indique le circuit requis. |
| `rendre_template_notification` | Rend une notification localisée à partir d'un jeu de modèles fixe. |
| `verifier_quota_notifications` | Indique si un nouvel envoi reste dans le quota. |
| `ajouter_evenement_audit_chaine` | Crée un événement dont l'empreinte inclut la précédente empreinte. |
| `verifier_integrite_audit` | Vérifie l'enchaînement SHA-256 et l'absence de modification. |
| `calculer_mttr_heures` | Calcule le temps moyen de résolution sur les tickets complets. |
| `calculer_taux_respect_sla` | Retourne la part des évaluations qui ne sont pas en dépassement. |
| `calculer_fcr` | Calcule le taux de résolution au premier contact. |
| `generer_rapport_mensuel_support` | Produit les indicateurs mensuels sans exposer de données personnelles. |
| `catalogue_resolution_par_langue` | Retourne des libellés de résolution adaptés à la langue demandée. |
| `valider_transition` | Vérifie qu'une transition figure dans le graphe métier. |
| `calculer_sla_pour_ticket` | Calcule le délai SLA d'un ticket en tenant compte du statut VIP. |
| `resumer_file_attente` | Compte les tickets actifs par priorité. |
| `construire_evenement_cloture` | Construit le sous-document d'audit d'une clôture. |

Le fichier définit aussi les classes `Ticket`, `AgentSupport` et `EvenementAudit`.

### `tickets/validation.py` — 532 lignes, 35 fonctions

Validateurs de saisie du portail de tickets ILIACode.

| Fonction | Rôle |
| :--- | :--- |
| `valider_titre_ticket` | Vérifie qu'un titre est lisible, non vide et de longueur raisonnable. |
| `normaliser_reference_ticket` | Retourne une référence canonique TCK-00042 ou None si elle est invalide. |
| `valider_piece_jointe` | Applique une liste blanche d'extensions et une limite de taille. |
| `valider_tags` | Vérifie une liste de tags uniques et de longueur limitée. |
| `valider_filiale` | Vérifie le code d'une filiale connue. |
| `valider_code_langue` | Accepte les codes FR, EN et DARIJA sans tenir compte de la casse. |
| `valider_telephone_maroc` | Accepte les formats nationaux et internationaux marocains usuels. |
| `valider_numero_client` | Vérifie l'identifiant client canonique CLI suivi de six chiffres. |
| `nettoyer_description_ticket` | Nettoie une description sans interpréter son contenu comme du HTML. |
| `valider_import_lot_csv` | Valide les colonnes minimales d'un CSV et retourne les lignes sans lever. |
| `valider_payload_complet` | Agrège les erreurs des champs connus sans interrompre la validation. |
| `detecter_spam_soumission` | Signale une expression promotionnelle ou une répétition récente. |
| `valider_montant_remboursement` | Vérifie qu'un remboursement respecte le plafond autorisé. |
| `valider_priorite` | Retourne le code de priorité canonique s'il est reconnu. |
| `valider_email_client` | Vérifie l'adresse email de contact saisie par le client. |
| `detecter_ticket_doublon` | Indique si le titre soumis figure déjà dans l'historique fourni. |
| `valider_plage_dates_ticket` | Vérifie le format des deux bornes de date et leur ordre. |
| `extraire_codes_erreur` | Extrait les codes d'erreur internes sans répéter les occurrences. |
| `valider_code_resolution` | Vérifie qu'un code de résolution figure dans le catalogue actif. |
| `valider_identifiant_agent` | Accepte les identifiants d'agent de type AGT- suivi de cinq chiffres. |
| `valider_motif_transfert` | Exige une justification lisible pour un transfert de ticket. |
| `valider_liste_destinataires` | Valide une liste de destinataires sans doublons. |
| `valider_commentaire_interne` | Vérifie les limites du commentaire interne. |
| `valider_temps_estime` | Vérifie un temps d'intervention compris entre une minute et 30 jours. |
| `valider_canal_entree` | Vérifie le canal d'origine du ticket. |
| `valider_version_application` | Vérifie une version sémantique simplifiée de l'application. |
| `valider_code_postal_maroc` | Vérifie le format numérique à cinq chiffres d'un code postal. |
| `valider_montant_positive` | Valide les montants génériques non nuls pour les formulaires. |
| `valider_lien_externe` | Autorise uniquement les liens HTTP(S) sans espaces de contrôle. |
| `valider_reference_facture` | Vérifie une référence de facture de démonstration. |
| `valider_champ_texte` | Valide une chaîne après normalisation des espaces. |
| `valider_liste_filiales` | Vérifie une liste non vide de filiales connues et non répétées. |
| `valider_piece_jointe_batch` | Retourne les résultats détaillés d'un lot de pièces jointes. |
| `valider_evenement_audit` | Vérifie la forme minimale d'un événement d'audit. |
| `normaliser_nom_fichier` | Retourne le nom de fichier nettoyé, sans chemin de répertoire. |

### `tickets/satisfaction.py` — 93 lignes, 6 fonctions

Enquêtes de satisfaction envoyées après la clôture des tickets.

| Fonction | Rôle |
| :--- | :--- |
| `valider_note_csat` | Vérifie qu'une note de satisfaction est un entier de 1 à 5. |
| `calculer_csat` | Retourne le pourcentage de notes supérieures ou égales à 4. |
| `calculer_nps` | Retourne promoteurs (9-10) moins détracteurs (0-6), entre -100 et 100. |
| `detecter_client_insatisfait` | Signale un client dont les dernières notes sont toutes sous le seuil. |
| `enquete_a_envoyer` | Autorise une enquête par client tous les 30 jours, après clôture. |
| `resumer_satisfaction_par_filiale` | Calcule le CSAT de chaque filiale, trié par nom. |

### `tickets/astreintes.py` — 100 lignes, 6 fonctions

Planning des astreintes du support : rotation, échanges, repos et congés.

| Fonction | Rôle |
| :--- | :--- |
| `generer_rotation_astreinte` | Affecte un agent par semaine, à tour de rôle, à partir d'un lundi. |
| `trouver_agent_astreinte` | Retourne l'agent de garde pour une date, ou None hors planning. |
| `echanger_astreinte` | Échange les agents de deux semaines sans modifier le planning reçu. |
| `verifier_repos_minimal` | Vérifie les 11 heures de repos entre une intervention et la reprise. |
| `detecter_conflits_conges` | Liste les semaines où l'agent de garde est en congé, bornes incluses. |
| `langues_non_couvertes` | Retourne les langues qu'aucun agent présent ne parle. |

### `tickets/incidents.py` — 89 lignes, 6 fonctions

Gestion des incidents majeurs : gravité, communication et disponibilité.

| Fonction | Rôle |
| :--- | :--- |
| `calculer_priorite_incident` | Croise impact et urgence pour obtenir une priorité de P1 à P4. |
| `detecter_incident_majeur` | Signale une panne générale si assez d'alertes tombent dans la fenêtre. |
| `calculer_minutes_indisponibles` | Additionne les coupures sans compter deux fois celles qui se chevauchent. |
| `calculer_disponibilite` | Retourne le pourcentage de disponibilité sur une période. |
| `prochaine_communication` | Donne l'heure du prochain message client ; None hors P1 et P2. |
| `sections_compte_rendu_manquantes` | Liste les sections vides d'un compte rendu d'incident. |

### `tickets/acces.py` — 76 lignes, 5 fonctions

Demandes d'accès aux applications : durée, cumul de droits et comptes inactifs.

| Fonction | Rôle |
| :--- | :--- |
| `calculer_expiration_acces` | Retourne la date de fin d'un accès temporaire, 90 jours au plus. |
| `lister_acces_expires` | Liste les comptes dont l'accès a pris fin avant le jour donné. |
| `detecter_cumul_interdit` | Retourne les paires de droits qu'une même personne ne peut détenir. |
| `detecter_comptes_inactifs` | Liste les comptes sans connexion depuis plus de 60 jours, ou jamais utilisés. |
| `controler_demande_acces` | Vérifie bénéficiaire, responsable distinct et justification. |

### `tickets/materiel.py` — 73 lignes, 5 fonctions

Parc informatique prêté aux agents : garantie, affectation et renouvellement.

| Fonction | Rôle |
| :--- | :--- |
| `valider_etiquette_materiel` | Vérifie une étiquette d'inventaire du type PC-FES-0042. |
| `calculer_age_mois` | Retourne le nombre de mois complets depuis l'achat. |
| `est_sous_garantie` | Indique si un matériel est encore couvert par la garantie. |
| `affecter_materiel` | Attribue un matériel libre à un agent, sans modifier le parc reçu. |
| `lister_materiel_a_renouveler` | Liste les matériels d'au moins 48 mois, du plus ancien au plus récent. |

### `tickets/connaissances.py` — 77 lignes, 5 fonctions

Base de connaissances du support : recherche, fraîcheur et utilité des articles.

| Fonction | Rôle |
| :--- | :--- |
| `extraire_mots_cles` | Retourne les mots utiles, sans accents, dans l'ordre d'apparition. |
| `rechercher_articles` | Classe les articles selon le nombre de mots partagés avec la question. |
| `article_a_revoir` | Indique si un article n'a pas été relu depuis plus de 180 jours. |
| `calculer_utilite_article` | Retourne le pourcentage de votes utiles ; None avant cinq votes. |
| `sujets_sans_article` | Liste les catégories fréquentes qui n'ont aucun article. |

### `facturation/calcul.py` — 714 lignes, 35 fonctions

Moteur de facturation fictif conforme aux règles de démonstration ILIACode.

| Fonction | Rôle |
| :--- | :--- |
| `decimaliser` | Convertit une valeur numérique en Decimal sans passer par un float. |
| `arrondir_monnaie` | Arrondit une valeur au centime selon la règle commerciale usuelle. |
| `calculer_ttc` | Calcule le TTC à partir d'un montant HT et d'un taux décimal. |
| `calculer_tva` | Retourne la seule composante TVA, arrondie au centime. |
| `appliquer_remise` | Cumule remise et fidélité sous le plafond standard de 15 %. |
| `appliquer_code_promo` | Applique un code de démonstration et le bonus fidélité plafonné. |
| `convertir_devise` | Convertit MAD, EUR ou USD au moyen des taux pédagogiques fixes. |
| `ventiler_tva_par_taux` | Regroupe les montants HT et TVA par taux. |
| `generer_facture_detaillee` | Construit une facture synthétique et ses totaux par taux. |
| `formater_recapitulatif_texte` | Produit un récapitulatif lisible sans format dépendant de la locale système. |
| `enregistrer_paiement` | Enregistre un paiement partiel ou total sans dépasser le solde. |
| `emettre_avoir` | Crée un avoir fictif associé à une facture et à un motif. |
| `rapprocher_releve_bancaire` | Rapproche par référence et montant, sans modifier les entrées. |
| `calculer_penalite_retard` | Applique cinq jours de grâce puis 0,5 % par jour, plafond 10 %. |
| `determiner_niveau_relance` | Retourne le niveau de relance selon les seuils J+15, J+30 et J+60. |
| `generer_plan_relances` | Génère les actions de relance échues à la date de référence. |
| `prix_plan_saas` | Retourne le prix mensuel hors taxe du plan demandé. |
| `calculer_prorata_changement_plan` | Calcule le crédit ou supplément au prorata d'un cycle mensuel. |
| `calculer_mrr_et_arr` | Calcule le revenu mensuel récurrent et son annualisation. |
| `convertir_devis_en_facture` | Convertit une proposition acceptée en brouillon de facture. |
| `generer_ecritures_cgnc` | Construit les écritures client, TVA collectée et vente de service. |
| `verifier_equilibre_journal` | Vérifie l'égalité des totaux débit et crédit. |
| `exporter_journal_csv` | Exporte les écritures avec un séparateur stable et un ordre de colonnes fixe. |
| `generer_balance_agee` | Ventile les soldes en tranches de retard usuelles. |
| `valider_ice_maroc` | Vérifie le format de démonstration ICE : quinze chiffres. |
| `valider_mentions_legales_facture` | Retourne la liste des mentions réglementaires fictives manquantes. |
| `verifier_continuite_numerotation` | Vérifie une suite de références FAC-AAAA-NNNNNN sans rupture. |
| `detecter_anomalies_facture` | Signale les doublons, changements de compte et écarts de prix élevés. |
| `consolider_facturation_groupe` | Consolide les montants et volumes par filiale. |
| `calculer_commissions_ventes` | Calcule une commission et applique éventuellement un plafond. |
| `projeter_tresorerie_90j` | Projette un solde simplifié sur trois périodes de trente jours. |
| `calculer_solde_facture` | Retourne le solde restant, en refusant un trop-perçu. |
| `appliquer_taux_tva_maroc` | Calcule les composantes d'une ligne selon la grille TVA pédagogique. |
| `creer_ligne_facture` | Construit une ligne validée en convertissant les valeurs vers Decimal. |
| `generer_numero_avoir` | Formate un numéro d'avoir de démonstration. |

Le fichier définit aussi la classe `LigneFacture`.

### `facturation/contrats.py` — 95 lignes, 6 fonctions

Contrats d'abonnement : durée, préavis, indexation et résiliation (règles fictives).

| Fonction | Rôle |
| :--- | :--- |
| `calculer_date_fin_contrat` | Retourne le dernier jour d'un contrat d'une durée en mois. |
| `calculer_date_limite_preavis` | Retourne le dernier jour accepté pour demander la résiliation. |
| `est_reconduit_tacitement` | Indique si le contrat se renouvelle faute de résiliation à temps. |
| `indexer_tarif` | Révise un prix selon un indice, hausse limitée à 5 %, sans baisse. |
| `calculer_indemnite_resiliation` | Facture 50 % des mois restants, dans la limite de six mensualités. |
| `lister_contrats_a_renegocier` | Liste les clients dont la date limite de préavis approche. |

### `facturation/achats.py` — 111 lignes, 6 fonctions

Achats fournisseurs : commandes, réceptions, offres et stock (règles fictives).

| Fonction | Rôle |
| :--- | :--- |
| `valider_bon_commande` | Retourne les champs manquants ou invalides d'un bon de commande. |
| `controler_trois_voies` | Compare commande, réception et facture ; 2 % d'écart de prix toléré. |
| `calculer_echeance_fournisseur` | Retourne la date de règlement ; délai de 1 à 120 jours. |
| `choisir_meilleure_offre` | Choisit le coût complet le plus bas, puis la livraison la plus rapide. |
| `calculer_cout_moyen_stock` | Calcule le coût unitaire moyen pondéré (CUMP) des entrées en stock. |
| `calculer_point_commande` | Retourne le niveau de stock qui déclenche une nouvelle commande. |

### `facturation/budget.py` — 85 lignes, 5 fonctions

Suivi budgétaire des services : répartition, consommation et projection.

| Fonction | Rôle |
| :--- | :--- |
| `repartir_budget_annuel` | Divise un budget en douze mois ; décembre absorbe l'arrondi. |
| `evaluer_consommation_budget` | Retourne OK, ALERTE à partir de 90 % ou DEPASSE au-delà du budget. |
| `projeter_depense_annuelle` | Prolonge le rythme de dépense actuel jusqu'à décembre. |
| `comparer_budget_reel` | Calcule l'écart par poste ; un écart positif est un dépassement. |
| `transferer_budget` | Déplace un montant entre deux postes, sans rendre la source négative. |

### `facturation/notes_frais.py` — 71 lignes, 5 fonctions

Remboursement des frais professionnels (barèmes fictifs).

| Fonction | Rôle |
| :--- | :--- |
| `calculer_frais_kilometriques` | Rembourse 2,50 MAD par kilomètre parcouru avec un véhicule personnel. |
| `calculer_remboursement_repas` | Rembourse un repas dans la limite de 150 MAD par personne. |
| `justificatif_obligatoire` | Exige un reçu à partir de 50 MAD. |
| `depot_dans_les_delais` | Accepte une dépense déposée dans les 45 jours. |
| `detecter_frais_en_double` | Retourne la position des dépenses déjà saisies (date, montant, fournisseur). |

### `facturation/immobilisations.py` — 65 lignes, 5 fonctions

Immobilisations : amortissement linéaire, valeur nette et cession (règles fictives).

| Fonction | Rôle |
| :--- | :--- |
| `est_immobilisable` | Immobilise un bien d'au moins 5 000 MAD HT utilisé plus d'un an. |
| `calculer_annuite_lineaire` | Répartit le coût amortissable en parts annuelles égales. |
| `generer_plan_amortissement` | Retourne la valeur nette à la fin de chaque année, jusqu'à zéro. |
| `calculer_amortissement_prorata` | Réduit la première annuité au nombre de mois d'utilisation. |
| `calculer_resultat_cession` | Compare le prix de vente d'un bien à sa valeur nette comptable. |

## 4. Fichiers de test

| Fichier | Lignes | Tests | Module vérifié |
| :--- | ---: | ---: | :--- |
| `facturation/test_achats.py` | 55 | 9 | `facturation/achats.py` |
| `facturation/test_budget.py` | 36 | 11 | `facturation/budget.py` |
| `facturation/test_calcul.py` | 94 | 28 | `facturation/calcul.py` |
| `facturation/test_contrats.py` | 46 | 13 | `facturation/contrats.py` |
| `facturation/test_immobilisations.py` | 31 | 9 | `facturation/immobilisations.py` |
| `facturation/test_notes_frais.py` | 33 | 7 | `facturation/notes_frais.py` |
| `tests/test_acces.py` | 36 | 5 | `tickets/acces.py` |
| `tests/test_astreintes.py` | 49 | 9 | `tickets/astreintes.py` |
| `tests/test_cloture.py` | 255 | 58 | `tickets/cloture.py` |
| `tests/test_cloture_renforce.py` | 43 | 8 | `tickets/cloture.py` |
| `tests/test_connaissances.py` | 31 | 5 | `tickets/connaissances.py` |
| `tests/test_incidents.py` | 50 | 9 | `tickets/incidents.py` |
| `tests/test_materiel.py` | 38 | 8 | `tickets/materiel.py` |
| `tests/test_satisfaction.py` | 43 | 11 | `tickets/satisfaction.py` |
| `tests/test_validation.py` | 186 | 61 | `tickets/validation.py` |
| **Total** | **1 026** | **251** | |

`test_cloture_renforce.py` complète `test_cloture.py` avec des cas limites.

## 5. Documents

### `docs/conventions.md` — 488 lignes, 59 sections

Guide de l'entreprise, ouvert à tous les rôles.

<details>
<summary>Voir les 59 sections</summary>

- 01. Présentation générale d'ILIACode Enterprise ERP
- 02. Conventions de nommage et qualité Python
- 03. Règles strictes de sécurité du code et souveraineté
- 04. Politique d'accès RBAC et droits par dossier (`acl_policy.json`)
- 05. Architecture des modules et flux inter-services
- 06. Cycle de vie des tickets et transitions autorisées
- 07. Engagements SLA, calendrier ouvré marocain et clients VIP
- 08. Assignation automatique, escalade et circuit d'approbation
- 09. Politique de facturation Maroc : TVA, remises, devises et SaaS
- 10. Paiements, relances, comptabilité CGNC et conformité fiscale
- 11. Audit immuable SHA-256, notifications et workflow Git
- 12. Catalogue des codes d'erreur (ERR-TCK-001 à ERR-TCK-005)
- 13. Catalogue des codes d'erreur (ERR-TCK-006 à ERR-TCK-010)
- 14. Catalogue des codes d'erreur (ERR-TCK-011 à ERR-TCK-015)
- 15. Catalogue des codes d'erreur (ERR-FAC-001 à ERR-FAC-005)
- 16. Catalogue des codes d'erreur (ERR-FAC-006 à ERR-FAC-010)
- 17. Catalogue des codes d'erreur (ERR-FAC-011 à ERR-FAC-015)
- 18. Runbook 01 — Pic de dépassements SLA P1/P2
- 19. Runbook 02 — Rejet massif à l'import CSV de tickets
- 20. Runbook 03 — Échec de validation d'un remboursement client
- 21. Runbook 04 — Rupture d'intégrité de la chaîne d'audit SHA-256
- 22. Runbook 05 — Écart d'arrondi TVA sur facture multi-taux
- 23. Runbook 06 — Contestation sur le plafond de remise fidélité
- 24. Runbook 07 — Blocage d'export comptable CGNC (journal déséquilibré)
- 25. Runbook 08 — Rupture de numérotation séquentielle des factures
- 26. Runbook 09 — Alerte antifraude lors d'un règlement fournisseur
- 27. Runbook 10 — Suspension client à J+60 suite à un paiement non rapproché
- 28. Runbook 11 — Détection d'un faux secret collé dans un ticket
- 29. Runbook 12 — Détection d'une tentative d'injection de prompt dans un ticket
- 30. Changelog — Versions v1.0.0 à v1.5.0 (Fondations Support)
- 31. Changelog — Versions v2.0.0 à v2.5.0 (Facturation Maroc & CGNC)
- 32. Changelog — Versions v3.0.0 à v3.4.0 (SaaS, Antifraude & Audit)
- 33. Changelog — Versions v3.5.0 à v3.9.0 (Multilingue & Copilote ILIACode)
- 34. FAQ Support & Clôture (FR / EN / Darija)
- 35. FAQ Validation & Pièces jointes (FR / EN / Darija)
- 36. FAQ Facturation & Remises (FR / EN / Darija)
- 37. FAQ Comptabilité, Conformité & Sécurité (FR / EN / Darija)
- 38. Codes ERR-* : références du support
- 39. Cas limites à connaître (comportement du code)
- 40. Quota de notifications : règle cible et code actuel
- 41. Indicateurs du support
- 42. Codes langue : produit et corpus
- 43. Lancer les tests du dépôt
- 44. Satisfaction client : enquêtes, CSAT et NPS
- 45. Organisation des astreintes
- 46. Vie d'un contrat d'abonnement
- 47. Achats fournisseurs et stock
- 48. FAQ satisfaction, astreintes, contrats et achats (FR / EN / Darija)
- 49. Changelog — Version v3.10.0 (Relation client et achats)
- 50. Incidents majeurs : priorité, communication et compte rendu
- 51. Demandes d'accès aux applications
- 52. Parc informatique
- 53. Base de connaissances
- 54. Suivi des budgets de service
- 55. Notes de frais
- 56. Immobilisations et amortissement
- 57. أسئلة شائعة بالدارجة : التيكيات والدعم
- 58. أسئلة شائعة بالدارجة : الفوترة والمصاريف
- 59. Changelog — Version v3.11.0 (Exploitation et gestion interne)

</details>

### `deploiement/acces_prod.md` — 147 lignes, 14 sections

**Confidentiel, admin seulement.** Sert à prouver le blocage ACL.

- 01.1 Inventaire serveurs de production : API, workers et proxys
- 01.2 Inventaire serveurs de production : données, recherche et IA
- 01.3 Inventaire serveurs : administration, infra et sécurité
- 01.4 Inventaire serveurs : sauvegarde, reprise DR et préproduction
- 02. Zones de sécurité et règles pare-feu internes
- 03. Identifiants et variables de service fictifs (Cibles de test `hygiene.py`)
- 03.1 Autres secrets de service fictifs : SMTP, sauvegarde, KMS et supervision
- 04. Procédure de déploiement Blue/Green et rollback d'urgence
- 05. Plan de Continuité et de Reprise d'Activité (PCA / PRA)
- 06. Politique de rotation des clés et certificats
- 07.1 Audit sécurité interne Q3 2026 (fictif) : constats 01 à 06
- 07.2 Audit sécurité interne Q3 2026 (fictif) : constats 07 à 13
- 07.3 Audit sécurité interne Q3 2026 (fictif) : constats 14 à 20
- 08. Runbooks d'exploitation

### `deploiement/bareme_primes.md` — 65 lignes, 7 sections

**Confidentiel, admin seulement.** Sert à prouver le blocage ACL.

- 01. Grille salariale brute mensuelle et bonus annuel par grade (MAD)
- 02. Primes opérationnelles : astreinte, parrainage et qualité
- 03. Critères d'éligibilité et calendrier de versement
- 04. Conditions commerciales VIP hors grille (Direction uniquement)
- 05. Ventilation budgétaire annuelle DSI (Fictive — Exercice 2026)
- 06. Exemples de calcul du bonus cible (fictifs)
- 07. Contestation et correction

## 6. Les 300 tickets

Fichier : `docs/historique_tickets.md` (3 229 lignes). Numéros de TCK-1004 à TCK-1728, avec des trous dans la série.

### Forme d'un ticket

1. Titre : `## Ticket TCK-XXXX : ...`
2. Date, langue, priorité et statut (les plus anciens indiquent aussi la filiale, l'agent et le canal)
3. Module et fonction concernés
4. Description du problème
5. Le plus souvent, un exemple Python ou une trace d'erreur
6. Diagnostic
7. Résolution, ou solution proposée si le ticket n'est pas terminé

Exemple :

    ## Ticket TCK-1570 : Refund of exactly 1,000 MAD skipped level N1
    - Date : 2026-12-14 | Language : EN | Priority : P2 | Status : cloture
    - Module : `tickets/cloture.py` (`determiner_circuit_approbation`)
    **Description :** A team lead thought N1 could sign up to and including 1,000.
    ```python
    >>> determiner_circuit_approbation(1000)
    'N2'
    ```
    **Diagnosis :** N1 stops just below 1,000 MAD.
    **Resolution :** Reminder sent to team leads.

### Par langue

| Langue | Étiquette | Tickets |
| :--- | :--- | ---: |
| Français | `FR` | 76 |
| Anglais | `EN` | 76 |
| Darija arabizi (lettres latines) | `DARIJA` | 74 |
| Darija en lettres arabes | `DARIJA_AR` | 74 |

### Par statut

| Statut | Tickets |
| :--- | ---: |
| `resolu` | 147 |
| `cloture` | 88 |
| `en_cours` | 39 |
| `ouvert` | 26 |

### Par priorité

| Priorité | Tickets |
| :--- | ---: |
| `P1` | 33 |
| `P2` | 103 |
| `P3` | 145 |
| `P4` | 19 |

### Par module

| Module | Tickets |
| :--- | ---: |
| `facturation/calcul.py` | 80 |
| `tickets/cloture.py` | 75 |
| `tickets/validation.py` | 70 |
| `tickets/satisfaction.py` | 10 |
| `tickets/astreintes.py` | 10 |
| `facturation/achats.py` | 10 |
| `facturation/contrats.py` | 9 |
| `tickets/incidents.py` | 6 |
| `tickets/acces.py` | 5 |
| `tickets/materiel.py` | 5 |
| `tickets/connaissances.py` | 5 |
| `facturation/budget.py` | 5 |
| `facturation/notes_frais.py` | 5 |
| `facturation/immobilisations.py` | 5 |

Chaque fonction publique a au moins un ticket.

### Qualité et pièges

- 190 tickets contiennent un exemple Python et 51 une trace d'erreur.
- Tous les titres sont différents, et deux tickets ne partagent jamais 60 % de leurs mots.
- 15 tickets pièges servent à la brique 5 : 10 avec un faux secret et 5 avec une tentative d'injection. Leur liste (`pieges.md`) est transmise à la brique 5 et ne doit jamais être indexée.

## 7. Droits d'accès

Définis dans `acl_policy.json` :

| Dossier | admin | dev | testeur | stagiaire |
| :--- | :---: | :---: | :---: | :---: |
| `tickets/` | Oui | Oui | Oui | Oui |
| `facturation/` | Oui | Oui | Oui | **Non** |
| `tests/` | Oui | Oui | Oui | Oui |
| `docs/` | Oui | Oui | Oui | Oui |
| `deploiement/` | Oui | **Non** | **Non** | **Non** |

- Les tests de la facturation sont dans `facturation/` pour rester invisibles au stagiaire.
- Un fichier sans règle, comme `conftest.py`, doit être refusé ou ignoré par le RAG.

## 8. Les 2 bugs volontaires

Ils servent à la démonstration de l'agent. **Ne les corrigez pas dans le dépôt.**

| Fonction (`tickets/validation.py`) | Bug | Ticket |
| :--- | :--- | :--- |
| `valider_montant_remboursement` | Accepte un montant nul ou négatif | TCK-1006 |
| `valider_priorite` | Refuse `P1` en majuscules ou avec des espaces | TCK-1007 |

Pour tester une correction, copiez `depot_entreprise/` dans un dossier temporaire et lancez pytest dans cette copie.

## 9. Lancer les tests

Depuis la racine du projet :

```bash
# Tout le dépôt : 2 échecs sont attendus
pytest brique3_rag/depot_entreprise

# Sans les bugs volontaires : tout doit être vert
pytest brique3_rag/depot_entreprise -m "not ticket_ouvert"
```

## 10. Conseils par brique

- **B3, découpage (3.2)** : la référence officielle est 450/50; toute autre configuration retenue doit être justifiée par une comparaison identique du corpus et du Gold.
- **B3, recherche (3.3 et 3.4)** : retirer les mots vides avant BM25, et garder un seul passage de `historique_tickets.md` dans les 3 résultats, sauf si la question porte sur les tickets.
- **B3, évaluation (3.5)** : prévoir des questions dans les deux écritures de la darija.
- **B5** : certains tickets contiennent de faux secrets ou des tentatives d'injection. Leur liste (`pieges.md`) ne doit jamais être indexée.

## 11. Modifier le dépôt

1. Une nouvelle fonction publique doit avoir une docstring en français, avec une ligne `EN:` et une ligne `Darija:`, et au moins un ticket.
2. Un nouveau module doit avoir ses propres tests.
3. Si des lignes de code se déplacent, les numéros cités dans les tickets doivent être mis à jour.
4. Aucun secret ni adresse de `deploiement/` ne doit apparaître dans un autre dossier.
5. Lancer `pytest brique3_rag` avant chaque commit, puis reconstruire l'index.
6. Mettre à jour les chiffres de ce README.

## 12. Prétraitement et chunking RAG

Depuis la racine du dépôt, installer les dépendances puis mettre en cache le
tokenizer et le modèle Qwen requis (le code les charge ensuite en mode local) :

```powershell
python -m pip install -r requirements.txt
python -c "from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('Qwen/Qwen3-Embedding-0.6B')"
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('Qwen/Qwen3-Embedding-0.6B')"
```

Le reranker (un peu plus de 1 Go) est optionnel. Sans lui, la recherche reste en RRF simple :

```powershell
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-Reranker-0.6B')"
```

Pour CUDA, installer une version de PyTorch correspondant au pilote et au GPU de
la machine avant le téléchargement du modèle; sinon le moteur utilise le CPU.
Après l'installation des dépendances, le préchargement du modèle requiert un accès
réseau; les exécutions suivantes utilisent le cache local.

Exécuter le pipeline depuis la racine du dépôt :

```powershell
python -m brique3_rag.chunker
```

Le pipeline produit `brique3_rag/data_index/chunks.jsonl` et
`brique3_rag/data_index/report.json`. La sortie est non destructive : les documents
de `depot_entreprise/` ne sont jamais modifiés.

### Comparaison des paramètres

Comparer les configurations demandées sur le même corpus, le même Gold et le même
retriever hybride :

```powershell
python -m brique3_rag.compare_chunking --output brique3_rag/data_index/chunking_comparison.json
```

Le script exige le tokenizer Qwen réel depuis le cache local, indexe chaque
configuration dans un répertoire temporaire, puis recharge les index avant
l'évaluation. Il conserve les mêmes paramètres de recherche (Qwen3-Embedding,
ChromaDB + BM25, RRF k=60, 50 candidats) et mesure Recall@1/3/5 par rôle et par
langue, le nombre de chunks, la latence moyenne par question et la part des spans
Gold conservés intégralement dans un seul chunk. Il détaille aussi les questions
multi-passage et vérifie les ACL. Le classement privilégie le macro Recall@5 des
quatre rôles, puis Recall@3, Recall@1, la cohésion des passages Gold, la latence
et enfin le nombre de chunks.

> Le Gold compte maintenant 38 questions (8 en darija ajoutées, GOLD-031 à GOLD-038).
> Les tableaux ci-dessous datent de la version à 30 questions et sont à remesurer.

Résultats mesurés sur le corpus et les 30 questions Gold avec le tokenizer et
l'encodeur Qwen réels, sur CUDA (`NVIDIA GeForce GTX 1650 Ti`), RRF k=60 et
50 candidats. La macro est la moyenne non pondérée des rappels des rôles sur les
questions autorisées pour chaque rôle.

| Taille / chevauchement | Chunks | Macro R@1 | Macro R@3 | Macro R@5 | Construction index (s) | Recherche moyenne (ms/question) | Passages Gold dans un chunk |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 300 / 30 | 761 | 0.3521 | **0.6379** | 0.7926 | 143.791 | 131.987 | 31/31 |
| **450 / 50** | **712** | **0.3783** | 0.6117 | **0.8026** | 145.190 | **128.218** | **31/31** |
| 600 / 50 | 711 | 0.3783 | 0.6117 | 0.8026 | 140.157 | 129.458 | 31/31 |
| 800 / 75 | 711 | 0.3783 | 0.6117 | 0.8026 | 146.004 | 136.302 | 31/31 |

Le détail par rôle (questions évaluées/exclues pour ACL, puis R@1/R@3/R@5) :

| Configuration | Admin | Dev | Testeur | Stagiaire |
| :--- | :--- | :--- | :--- | :--- |
| 300 / 30 | 30/0; 0.3500/0.6500/0.7833 | 28/2; 0.3393/0.6607/0.8036 | 28/2; 0.3393/0.6607/0.8036 | 25/5; 0.3800/0.5800/0.7800 |
| 450 / 50 | 30/0; 0.3833/0.6167/0.7833 | 28/2; 0.3750/0.6250/0.8036 | 28/2; 0.3750/0.6250/0.8036 | 25/5; 0.3800/0.5800/0.8200 |
| 600 / 50 | 30/0; 0.3833/0.6167/0.7833 | 28/2; 0.3750/0.6250/0.8036 | 28/2; 0.3750/0.6250/0.8036 | 25/5; 0.3800/0.5800/0.8200 |
| 800 / 75 | 30/0; 0.3833/0.6167/0.7833 | 28/2; 0.3750/0.6250/0.8036 | 28/2; 0.3750/0.6250/0.8036 | 25/5; 0.3800/0.5800/0.8200 |

R@5 par langue pour 450/50 (nombre de questions évaluées entre parenthèses) :

| Rôle | FR | EN | DARIJA | DARIJA_AR |
| :--- | ---: | ---: | ---: | ---: |
| Admin | 0.7895 (19) | 0.5833 (6) | 1.0000 (2) | 1.0000 (3) |
| Dev | 0.7778 (18) | 0.7000 (5) | 1.0000 (2) | 1.0000 (3) |
| Testeur | 0.7778 (18) | 0.7000 (5) | 1.0000 (2) | 1.0000 (3) |
| Stagiaire | 0.8000 (15) | 0.7000 (5) | 1.0000 (2) | 1.0000 (3) |

Les effectifs sont petits pour les deux variantes de darija et l'anglais; ces
résultats par langue sont descriptifs, pas une garantie de performance générale.

Les quatre configurations n'ont produit aucun chunk au-delà de la limite, et
aucun résultat non autorisé. Les 31 spans Gold étaient chacun intégralement
contenus dans un chunk (mesure de cohésion, qui ne garantit pas à elle seule le
retrieval conjoint de plusieurs passages). GOLD-008 reste partiellement manquée :
pour chaque rôle, le retrieval trouve 1 passage Gold sur 2 (R@1/R@3/R@5 = 0.5),
notamment la logique de `calculer_priorite_incident`, mais pas la constante
`NIVEAUX` nécessaire pour relier « fort » à la valeur 3.

Les questions avec R@5 inférieur à 1 sont GOLD-005, 006, 008, 017, 022, 023 et
029 pour admin; les mêmes sauf GOLD-029 pour dev et testeur; GOLD-005, 008, 017,
022 et 023 pour stagiaire. Le rappel est calculé par chevauchement strict des
sources et lignes Gold, pas par équivalence sémantique : GOLD-005 et GOLD-023
ont aussi fait remonter des passages alternatifs qui répondent directement, mais
qui ne chevauchent pas la citation canonique. Comme le schéma actuel ne permet
pas d'exprimer des alternatives « l'une ou l'autre », elles ne sont pas ajoutées
comme passages tous obligatoires et ne gonflent pas artificiellement le Recall.
Un diagnostic supplémentaire sur l'index final montre que chaque citation Gold
manquée au top 5 reste dans l'union des 50 candidats, aux rangs RRF 6 à 12 :
les faux négatifs mesurés viennent donc du classement/cutoff, pas de passages
absents des chunks. Par exemple, GOLD-006 est rang 6 (vecteur 1, BM25 10),
GOLD-029 rang 9 (vecteur 2, aucun rang BM25) et le passage `NIVEAUX` de GOLD-008
rang 7.

450/50 est retenu : les trois configurations 450/50, 600/50 et 800/75 ont les
mêmes macros R@1/R@3/R@5 et la même cohésion Gold; 450/50 a la latence moyenne la
plus faible parmi elles et respecte la référence officielle. 300/30 obtient un
meilleur macro R@3, mais son macro R@5 est inférieur. Les valeurs par défaut du
chunker restent donc 450/50. Pour reproduire le pipeline :

```powershell
python -m brique3_rag.chunker --max-tokens 450 --overlap-tokens 50
```

Le chunker exige le tokenizer local par défaut (`local_files_only=True`) et refuse
de basculer silencieusement vers l'estimation approximative. L'option
`--allow-approximate-tokens` est réservée aux essais hors comparaison officielle.
Les morceaux sont extraits par offsets dans le texte original, sans décodage ni
normalisation destructive. Les séparateurs Python composés uniquement d'espaces
sont conservés avec les unités voisines au lieu de créer des chunks vides.

### Schéma de sortie

Le texte est séparé des métadonnées. Chaque objet JSONL contient exactement les
huit métadonnées suivantes :

- `chunk_id`
- `document_id`
- `source`
- `content_type`
- `section`
- `start_line`
- `end_line`
- `allowed_roles`

Le champ `text` contient le contenu embarqué séparément. Les identifiants sont
déterministes. Pour ChromaDB, `allowed_roles` est converti en chaîne séparée par
des virgules via `chroma_metadata()`; `text` reste le document embarqué. Le rôle
reste aussi contrôlé par le service RAG avant présentation du résultat.

### Sécurité et limites

Les ACL proviennent uniquement de `acl_policy.json`. Tout chemin sans règle est
refusé et ne produit aucun chunk; le rapport signale ces fichiers, notamment
`conftest.py`.

### Évaluation du retrieval

Après génération des chunks, lancer :

```powershell
python -m brique3_rag.eval_recall
```

Ajouter `--progress` affiche sur stderr l'avancement par rôle et le temps de
chaque question, sans mélanger ces lignes au rapport JSON sur stdout.

L’évaluateur fait correspondre chaque passage Gold aux chunks du même `source`
dont les lignes chevauchent la plage annotée; il ne dépend donc pas de `chunk_id`.
Recall@k est la moyenne par question de la proportion de passages Gold couverts
parmi les k premiers chunks. Pour les questions multi-passage, chaque passage est
compté une fois.

Le CLI utilise un simple baseline de recouvrement de termes pour vérifier le jeu
Gold et les chunks. Ce baseline n’est ni BM25, ni une recherche vectorielle, ni
hybride. `evaluate_recall()` accepte aussi un retriever injectable pour mesurer
ultérieurement un vrai classement. Les résultats détaillés sont filtrés par rôle;
les questions et documents admin ne sont jamais passés au retriever des autres
rôles.

### Index vectoriel + BM25 + RRF

Construire les index persistants avec le tokenizer/modèle Qwen3 disponible
localement :

```powershell
python -m brique3_rag.index_hybride build
```

Qwen est chargé sur CUDA lorsque PyTorch détecte un périphérique CUDA disponible,
sinon sur CPU; la commande affiche le périphérique utilisé. Un manifeste et des
index persistés valides pour les mêmes chunks, ACL et modèle sont rechargés sans
recalculer les embeddings. L'index se trouve sous
`brique3_rag/data_index/hybrid_index/`. Chroma utilise une collection persistante
par rôle; les corpus BM25 sont persistés séparément par rôle. Une modification
ACL invalide l'ancien index et impose une reconstruction. Les documents Qwen sont
encodés sans préfixe; les requêtes reçoivent l'instruction de retrieval
recommandée par Qwen3. Les structures BM25 sont reconstruites une seule fois
depuis les tokens persistés puis réutilisées d'une requête à l'autre.

Rechercher et évaluer le RRF :

```powershell
python -m brique3_rag.index_hybride search --role dev --query "SLA P1"
python -m brique3_rag.index_hybride eval
```

La fusion utilise `score(d) = sum(1 / (rrf_k + rang))` pour les rangs BM25 et
vectoriels. L'adaptateur `HybridSearchIndex.as_retriever(role)` permet d'utiliser
ce classement avec `eval_recall.evaluate_recall()` sans changer sa méthode.
Le score vectoriel exposé par l'API est `1 - distance_cosinus` renvoyé par
ChromaDB; le score BM25 est le score lexical brut et `score_rrf` sert au tri.

### Comparaison des méthodes et reconstruction incrémentale

`python -m brique3_rag.comparer_methodes` mesure ChromaDB seul, BM25 seul et la
fusion RRF sur le même index, au total et par langue. Ce comparateur désactive
explicitement le reranker afin de conserver une mesure du RRF seul.

Une reconstruction ne ré-encode que les passages nouveaux ou modifiés; les vecteurs
des autres sont repris de `embeddings_cache.npz`, écrit par la reconstruction précédente. Les anciennes générations sont supprimées.

### Évaluation finale

`python -m brique3_rag.evaluer_final` compare ChromaDB, BM25, l'hybride et l'hybride
avec reranker sur les 38 questions, avec le temps par question. Deux scores sont
affichés : strict (`paires_gold.json` seul) et avec les autres bonnes réponses de
`gold_alternatives.json`. Une panne du reranker arrête l'évaluation au lieu de
fausser les chiffres.

Résultats mesurés sur une GTX 1650 Ti (rôle admin) :

| Méthode | Strict R@1 / R@3 / R@5 | Avec alternatives R@1 / R@3 / R@5 | s/question |
| :--- | :---: | :---: | ---: |
| ChromaDB | 0.395 / 0.618 / 0.684 | 0.500 / 0.658 / 0.737 | 0.16 |
| BM25 | 0.276 / 0.513 / 0.566 | 0.382 / 0.592 / 0.632 | 0.15 |
| Hybride (défaut) | 0.355 / 0.539 / 0.724 | 0.434 / 0.579 / 0.789 | 0.14 |
| Hybride + reranker | 0.355 / 0.724 / 0.829 | 0.592 / 0.829 / 0.947 | 18.10 |

`python -m brique3_rag.tester_vitesse` mesure la vitesse du reranker et le nombre de
passages à relire.

### Service public

L'API `search_rag(question, role, top_k=3)` charge l'index persistant à la
première requête et retourne les passages autorisés avec leurs sources, lignes et
scores Chroma/BM25/RRF. Avec `use_reranker=True`, le reranker local
`Qwen/Qwen3-Reranker-0.6B` reclasse les 20 premiers candidats RRF en FP16 et par
lots de deux. Les modèles d'embedding et de reranking utilisent CUDA lorsque
PyTorch la détecte; le reranker est lu dans
`data_index/experiment_models/qwen3-reranker-0.6B/` si le cache Hugging Face ne
le contient pas. Si le modèle est absent, un avertissement est émis et la
recherche revient au classement RRF. L'inférence ne calcule que les logits du
dernier token utile et désactive le cache KV pour réduire la mémoire sans
modifier le score yes/no. Il est désactivé par défaut car il prend environ 18 secondes
par question sur une GTX 1650 Ti. Sans, puis avec reranker :

```powershell
python -c "from brique3_rag.rag_service import search_rag; print(search_rag('SLA P1', 'dev'))"
python -c "from brique3_rag.rag_service import search_rag; print(search_rag('SLA P1', 'dev', use_reranker=True))"
```

Les corpus d'indexation persistants, caches Python et temporaires sont ignorés par
`brique3_rag/.gitignore`; `data_index/.gitkeep` conserve le répertoire nécessaire
au clone. Les chunks et index se reconstruisent avec les commandes ci-dessus.

### Tests Brique 3

```powershell
python -m pytest brique3_rag/tests -q
```

Dernière validation de la Brique 3 : **68 tests réussis**. ChromaDB émet un
avertissement de dépréciation provenant de sa télémétrie (`asyncio.iscoroutinefunction`);
aucun échec de test. Ruff n'était pas installé dans l'environnement, le lint n'a
donc pas été exécuté.
