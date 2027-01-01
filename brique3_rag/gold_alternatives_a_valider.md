# Passages alternatifs à valider pour le Gold

Ces citations ont été relevées en lisant directement les documents du corpus,
sans partir des résultats de recherche. Ce sont des candidats : ils ne modifient
pas le Gold et restent à valider manuellement.

## GOLD-001

- **Question :** Quel est le délai SLA standard d'un ticket P1 et que devient son délai pour un client VIP ?
- **Source :** `depot_entreprise/tickets/cloture.py`
- **Lignes :** 51, 344-353
- **Citation exacte :** `SLA_HEURES_PAR_PRIORITE = {"P1": 2, "P2": 8, "P3": 24, "P4": 72}` ; `return max(1, delai // 2) if client_vip else delai`
- **Pourquoi cela suffit :** P1 vaut 2 heures et le code divise le délai par deux pour un VIP, soit 1 heure.

## GOLD-002

- **Question :** Dans quelles conditions peut-on rouvrir un ticket clôturé ?
- **Source :** `depot_entreprise/tickets/cloture.py`
- **Lignes :** 65, 271
- **Citation exacte :** `DUREE_REOUVERTURE_JOURS = 14` ; `if age >= timedelta(days=DUREE_REOUVERTURE_JOURS):`
- **Pourquoi cela suffit :** Le contrôle refuse la réouverture lorsque le délai atteint 14 jours.

## GOLD-003

- **Question :** Quels éléments sont obligatoires pour clôturer un ticket avec cloturer_ticket ?
- **Source :** `depot_entreprise/tickets/cloture.py`
- **Lignes :** 165-169, 784
- **Citation exacte :** `if not isinstance(code, str) or code not in CODES_RESOLUTION:` ; `if not ticket.get("id") or not auteur or code_resolution not in CODES_RESOLUTION:`
- **Pourquoi cela suffit :** La fonction vérifie l'identifiant, l'auteur et l'appartenance du code à la liste officielle des résolutions.

## GOLD-005

- **Question :** Quelle remise totale maximale est autorisée sans accord exceptionnel de la Direction ?
- **Source :** `depot_entreprise/facturation/calcul.py`
- **Lignes :** 112-134
- **Citation exacte :** `"""Cumule remise et fidélité sous le plafond standard de 15 %.` ; `min(remise, limite)`
- **Pourquoi cela suffit :** La remise commerciale et la fidélité sont cumulées puis plafonnées à 15 % par défaut.

## GOLD-006

- **Question :** Quels sont les taux de TVA disponibles pour la facturation marocaine ?
- **Source :** `depot_entreprise/facturation/calcul.py`
- **Lignes :** 15-21
- **Citation exacte :** `"normal": Decimal("0.20"), "transport": Decimal("0.14"), "energie": Decimal("0.10"), "eau": Decimal("0.07"), "exonere": Decimal("0.00")`
- **Pourquoi cela suffit :** Le dictionnaire associe explicitement chaque catégorie à son taux.

## GOLD-007

- **Question :** Quelles notes contribuent positivement et négativement au calcul du NPS ?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 359
- **Citation exacte :** `- **NPS (\`calculer_nps\`)** : échelle de 0 à 10 ; promoteurs à 9 et 10, détracteurs de 0 à 6, neutres à 7 et 8.`
- **Pourquoi cela suffit :** La phrase donne les deux intervalles demandés et distingue les notes neutres.

## GOLD-008

- **Question :** How is an incident prioritized when impact and urgency are both strong?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 403
- **Citation exacte :** `- **Priorité (\`calculer_priorite_incident\`)** : impact et urgence valent 1 à 3 points. Total 6 = \`P1\`, 5 = \`P2\`, 4 = \`P3\`, moins = \`P4\`.`
- **Pourquoi cela suffit :** Deux valeurs fortes valent chacune 3 points ; leur total de 6 correspond à P1.

## GOLD-009

- **Question :** How often must customer updates be sent for P1 and P2 incidents?
- **Source :** `depot_entreprise/tickets/incidents.py`
- **Lignes :** 10
- **Citation exacte :** `FREQUENCE_COMMUNICATION_MINUTES = {"P1": 30, "P2": 120}`
- **Pourquoi cela suffit :** Le dictionnaire indique 30 minutes pour P1 et 120 minutes, soit 2 heures, pour P2.

## GOLD-011

- **Question :** Combien d'heures de repos minimum sont exigées après une intervention de nuit ?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 368
- **Citation exacte :** `- Après une intervention de nuit, l'agent a droit à **11 heures de repos** avant de reprendre (\`verifier_repos_minimal\`).`
- **Pourquoi cela suffit :** La phrase précise la durée minimale et le contexte de reprise après une intervention nocturne.

## GOLD-012

- **Question :** Quelle est la durée maximale d'un accès temporaire ?
- **Source :** `depot_entreprise/tickets/acces.py`
- **Lignes :** 9, 17-24
- **Citation exacte :** `DUREE_MAX_ACCES_JOURS = 90` ; `if not 1 <= jours <= DUREE_MAX_ACCES_JOURS:`
- **Pourquoi cela suffit :** La constante fixe le maximum à 90 jours et la fonction rejette toute durée supérieure.

## GOLD-013

- **Question :** À partir de combien de mois un matériel doit-il être proposé au renouvellement ?
- **Source :** `depot_entreprise/tickets/materiel.py`
- **Lignes :** 10, 62-71
- **Citation exacte :** `AGE_RENOUVELLEMENT_MOIS = 48` ; `if calculer_age_mois(item["achat"], jour) >= AGE_RENOUVELLEMENT_MOIS`
- **Pourquoi cela suffit :** Le seuil est 48 mois révolus et le filtre inclut les équipements qui l'atteignent.

## GOLD-014

- **Question :** À quel seuil le suivi budgétaire passe-t-il en ALERTE puis en DEPASSE ?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 435
- **Citation exacte :** `- État \`ALERTE\` à partir de **90 %** consommés, \`DEPASSE\` au-delà de 100 % (\`evaluer_consommation_budget\`).`
- **Pourquoi cela suffit :** La ligne donne le seuil d'alerte et la condition de dépassement.

## GOLD-015

- **Question :** À partir de quel montant faut-il un justificatif pour des notes de frais ?
- **Source :** `depot_entreprise/facturation/notes_frais.py`
- **Lignes :** 14, 41-47
- **Citation exacte :** `SEUIL_JUSTIFICATIF_MAD = Decimal("50")` ; `return decimaliser(montant) >= SEUIL_JUSTIFICATIF_MAD`
- **Pourquoi cela suffit :** La règle et le test incluent explicitement le seuil de 50 MAD.

## GOLD-016

- **Question :** Quand un bien est-il immobilisé plutôt que compté comme une charge ?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 452
- **Citation exacte :** `- Un bien d'au moins **5 000 MAD HT** utilisé plus d'un an est immobilisé ; sinon, c'est une charge (\`est_immobilisable\`).`
- **Pourquoi cela suffit :** La phrase donne simultanément le seuil de prix et la durée d'usage.

## GOLD-018

- **Question :** Comment résoudre le problème de titres de tickets considérés comme différents alors qu'ils ne diffèrent que par les espaces et les majuscules ?
- **Source :** `depot_entreprise/tickets/validation.py`
- **Lignes :** 270-286
- **Citation exacte :** `return _texte_normalise(titre_nouveau).casefold() in existants`
- **Pourquoi cela suffit :** Le titre soumis est normalisé pour les espaces puis comparé sans distinction de casse aux titres normalisés.

## GOLD-019

- **Question :** Why was a negative or zero refund amount incorrectly accepted?
- **Source :** `depot_entreprise/tickets/validation.py`
- **Lignes :** 235-243
- **Citation exacte :** `return montant <= plafond`
- **Pourquoi cela suffit :** Après le contrôle de type, le montant est seulement comparé au plafond ; aucun minimum positif n'est vérifié.

## GOLD-020

- **Question :** Why did valider_priorite reject the value 'P3 '?
- **Source :** `depot_entreprise/tickets/validation.py`
- **Lignes :** 246-255
- **Citation exacte :** `if priorite in PRIORITES_AUTORISEES:`
- **Pourquoi cela suffit :** La chaîne brute est testée telle quelle, sans suppression de l'espace final ni normalisation de casse.

## GOLD-021

- **Question :** Chno l-correctif bach nrefdu remboursement negatif wla sifr?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 97
- **Citation exacte :** `Exiger strictement 0 < montant <= plafond avant de lancer le circuit d'approbation.`
- **Pourquoi cela suffit :** La règle prescrit explicitement une borne inférieure strictement positive et le plafond maximal.

## GOLD-022

- **Question :** Quel est le circuit d'approbation d'un remboursement exact de 1 000 MAD ?
- **Source :** `depot_entreprise/tickets/cloture.py`
- **Lignes :** 500-516
- **Citation exacte :** `if montant < 1000: return "N1"` ; `if montant < 5000: return "N2"`
- **Pourquoi cela suffit :** À 1 000 MAD, la première condition est fausse et la seconde vraie ; le circuit est N2.

## GOLD-023

- **Question :** For a refund approval, what separation-of-powers rule must be respected?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 67
- **Citation exacte :** `- **Séparation des pouvoirs (\`verifier_separation_pouvoirs\`)** : le demandeur ne peut jamais approuver sa propre demande.`
- **Pourquoi cela suffit :** La règle dit explicitement que le demandeur et l'approbateur doivent être distincts.

## GOLD-024

- **Question :** Chkon kayji f garde f les trois premières semaines du planning lli bda f 7 décembre 2026?
- **Source :** `depot_entreprise/tickets/astreintes.py`
- **Lignes :** 12-27
- **Citation exacte :** `{"semaine": debut + timedelta(weeks=rang), "agent": agents[rang % len(agents)]}`
- **Pourquoi cela suffit :** L'index modulo fait alterner les deux agents chaque semaine, en commençant par le premier.

## GOLD-025

- **Question :** À partir de combien de retard une pénalité de retard commence-t-elle et quel plafond maximal ne doit pas être dépassé ?
- **Source :** `depot_entreprise/docs/conventions.md`
- **Lignes :** 80
- **Citation exacte :** `- **Pénalités de retard (\`calculer_penalite_retard\`)** : **0 MAD** pendant les 5 jours de grâce, puis **0,5 % par jour** à compter du 6e jour, **plafonné à 10 %** du TTC.`
- **Pourquoi cela suffit :** La ligne précise le premier jour facturé, le taux quotidien et le plafond.

## GOLD-027

- **Question :** إلا كان العقد كيسالي فـ31 مارس 2027 والزبون صيفط الإلغاء فـ18 دجنبر 2026، واش `est_reconduit_tacitement` كترجع True؟
- **Source :** `depot_entreprise/facturation/contrats.py`
- **Lignes :** 13, 35-52
- **Citation exacte :** `PREAVIS_JOURS = 60` ; `return demande_resiliation is None or demande_resiliation > calculer_date_limite_preavis(fin)`
- **Pourquoi cela suffit :** Le préavis est de 60 jours et le renouvellement n'a lieu que si la résiliation arrive après la date limite ; le 18 décembre précède cette limite pour une fin au 31 mars.

## GOLD-028

- **Question :** شحال خاص تكون نقطة الطلب ملي الاستهلاك اليومي 4.5 والوصل كيتاخد 3 أيام؟
- **Source :** `depot_entreprise/facturation/achats.py`
- **Lignes :** 99-111
- **Citation exacte :** `return math.ceil(consommation_jour * delai_jours) + stock_securite`
- **Pourquoi cela suffit :** Le calcul arrondit 4,5 × 3 = 13,5 à l'entier supérieur, soit 14, sans stock de sécurité indiqué.

## GOLD-031

- **Question :** Ch7al mn youm 3ndi bach ndefe3 note de frais mn ba3d ma nsref?
- **Source :** `depot_entreprise/facturation/notes_frais.py`
- **Lignes :** 15, 50-56
- **Citation exacte :** `DELAI_DEPOT_JOURS = 45` ; `return 0 <= (date_depot - date_depense).days <= DELAI_DEPOT_JOURS`
- **Pourquoi cela suffit :** Le délai maximal entre la dépense et le dépôt est de 45 jours.

## GOLD-033

- **Question :** Chmen droits ma ymkench ykono bjouj 3end nafs l-chakhs?
- **Source :** `depot_entreprise/tickets/acces.py`
- **Lignes :** 11-16
- **Citation exacte :** `frozenset({"creer_paiement", "valider_paiement"})` ; `frozenset({"modifier_audit", "lire_audit"})`
- **Pourquoi cela suffit :** Les deux paires incompatibles sont énumérées explicitement.

## GOLD-034

- **Question :** Ch7al mn devis khassna 3la l-a9al bach nkhtaro fournisseur?
- **Source :** `depot_entreprise/facturation/achats.py`
- **Lignes :** 65-73
- **Citation exacte :** `if len(candidates) < 2: raise ValueError("deux offres au minimum")`
- **Pourquoi cela suffit :** La fonction refuse moins de deux offres.

## GOLD-035

- **Question :** شحال ديال الأصوات خاص باش تبان النسبة ديال المقال؟
- **Source :** `depot_entreprise/tickets/connaissances.py`
- **Lignes :** 54-67
- **Citation exacte :** `"""Retourne le pourcentage de votes utiles ; None avant cinq votes.`
- **Pourquoi cela suffit :** Le résultat reste absent (`None`) tant que le total n'atteint pas cinq votes.

## GOLD-036

- **Question :** إمتى كتسالي الضمانة ديال الجهاز؟
- **Source :** `depot_entreprise/tickets/materiel.py`
- **Lignes :** 23-40
- **Citation exacte :** `return calculer_age_mois(achat, jour) < garantie_mois`
- **Pourquoi cela suffit :** Le matériel est couvert seulement avant d'atteindre la durée de garantie ; au jour anniversaire, la durée est atteinte.

## GOLD-037

- **Question :** شكون خاصو يوقع على استرجاع ديال 5000 درهم بالضبط؟
- **Source :** `depot_entreprise/tickets/cloture.py`
- **Lignes :** 500-516
- **Citation exacte :** `if montant < 5000: return "N2"` ; `return "DIRECTION"`
- **Pourquoi cela suffit :** À exactement 5 000 MAD, le seuil strictement inférieur à 5 000 est dépassé ; la fonction choisit la Direction.

## GOLD-038

- **Question :** شحال ف المية أكبر زيادة كل عام ف ثمن الاشتراك؟
- **Source :** `depot_entreprise/facturation/contrats.py`
- **Lignes :** 14, 55-64
- **Citation exacte :** `PLAFOND_INDEXATION = Decimal("0.05")` ; `"""Révise un prix selon un indice, hausse limitée à 5 %, sans baisse.`
- **Pourquoi cela suffit :** La constante et la fonction fixent la hausse annuelle maximale à 5 %.
