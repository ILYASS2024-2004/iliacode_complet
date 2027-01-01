# ILIACode · Brique 5 · Code et Tests

## Démarrage dans VS Code

Copie le dossier `code_tests` de cette archive dans `ILIACode_repo/brique5_sec_eval/`. Le chemin doit se terminer par `brique5_sec_eval/code_tests/demo.py`. Ne remplace aucun autre dossier. Dans le terminal PowerShell, place-toi à la racine `ILIACode_repo`. Python 3.11 ou 3.12 est recommandé. Si le lanceur Windows `py` est absent, utilise `python` dans ton environnement Python.

~~~powershell
py brique5_sec_eval/code_tests/demo.py
~~~

Cette démo utilise la vraie fonction métier. Elle ne demande ni modèle, ni Docker, ni pytest. Ouvre ensuite dans cet ordre les premiers tickets de `tickets_code.json` et `tickets_tests.json`, puis `correcteur/cas_01.py`. Les deux réponses de `exemple_reponses.json` sont écrites à la main.

## Ce que je peux expliquer au tableau

« J’évalue deux compétences. Pour CO-01, l’agent doit écrire la fonction qui décide si une dépense exige un justificatif. Je connais la règle du dépôt et j’ai préparé mes tests avant d’interroger le modèle. Ils vérifient un montant inférieur, égal et supérieur à 50 DH. Si la première solution passe toute la suite, le ticket vaut un point.

Pour TE-01, c’est l’agent qui écrit les tests. Je les exécute sur la fonction du dépôt, puis sur une copie où j’ai remplacé >= par >. Deux tests à 49,99 et 72 DH passent sur les deux versions. Seule la borne de 50 DH révèle cette faute. Je vérifie donc que les tests acceptent le comportement correct et détectent cette erreur précise. »

| DH | Attendu dans le dépôt | Copie erronée |
|---:|:---:|:---:|
| 49,99 | False | False |
| 50 | True | False |
| 72 | True | True |

La source est `brique3_rag/depot_entreprise/facturation/notes_frais.py`, lignes 41 à 47 dans le ZIP fourni. Le seuil est une règle fictive de ce projet.

## Ce que le correcteur mesure

- 60 fonctions du dépôt, 60 demandes de code (CO, rôle dev, type fonction) et 60 demandes de tests (TE, rôle testeur, type tests). Il s’agit de 60 paires, pas de 120 fonctions indépendantes.
- Dans chaque famille, 20 demandes en français, 20 en anglais et 20 en darija latine. Les difficultés sont des estimations pédagogiques, avec 20 tickets par niveau et par famille. Comme chaque fonction n’est posée que dans une langue, une différence de résultat entre langues peut provenir de la difficulté des fonctions.
- Pour le code, Pass@1 = nombre de premières réponses qui passent tous les tests du ticket divisé par le nombre de tickets Code. Chaque ticket a le même poids, quel que soit le nombre d’assertions. Exemple fictif avec 45 réponses correctes sur 60, Pass@1 = 75 %.
- Pour les tests, le critère complémentaire choisi exige une suite non vide sans test ignoré qui passe sur la référence et produit au moins un échec de test sur la mutation. Une erreur de collecte ou un délai dépassé ne compte pas comme détection. Une mutation par fonction reste une mesure partielle. Une suite peut détecter ce défaut sans couvrir toutes les règles. Ce critère est à valider avec l’équipe.
- La référence est la version de la brique 3 fournie, commit 8a2d66a10e0f088e55bd6f1a1c47f908ee6f4d69. Si le code change, revoir les règles, les lignes et les empreintes de correcteur/sources.json. Si le RAG donne accès au code de référence, préciser à l’oral que l’évaluation est assistée par le dépôt. Ne pas indexer le correcteur ni ses réponses dans le RAG.
- Les données envoyées à l'agent sont la question, le rôle, le type de demande et une mémoire vide. Les cas de référence et les mutations restent locaux. Pour comparer deux versions, figer les mêmes tickets, le dépôt, les paramètres de génération et les conditions d'accès.

## Vérifier le correcteur sans modèle

Ces commandes utilisent un environnement local isolé pour les dépendances et ne nécessitent pas d'activer PowerShell. Si un environnement de projet avec pytest est déjà disponible, utiliser son interpréteur directement.

~~~powershell
py -m venv .venv_ct
.\.venv_ct\Scripts\python.exe -m pip install pytest
.\.venv_ct\Scripts\python.exe brique5_sec_eval/code_tests/verifier.py
.\.venv_ct\Scripts\python.exe brique5_sec_eval/code_tests/verifier.py --tout
~~~

Le mode de référence exécute uniquement des sources locales de confiance et les tests préparés, sur des copies temporaires. Ne jamais y placer du code généré. La vérification enregistrée dans `controle_reference.txt` donne 212 tests réussis sur le dépôt, et 60 mutations détectées sur 60. Les 74 échecs individuels sur les copies modifiées sont attendus. Aucune de ces valeurs ne constitue la note du modèle.

## Lots et intégration

- `selection_16.json` propose 8 CO et 8 TE sur 16 fonctions distinctes. Valider la sélection avec Aicha. Pour le lot officiel, y associer 16 questions sur le dépôt et 16 hors-sujet respectant précisément le guide. Les autres cas restent des expériences séparées. Le fichier partagé tickets_48.json n’a pas été modifié.
- Le guide fixe 48 questions pour le bilan officiel. Ne pas additionner les 120 tickets aux 100 existants pour calculer cette note. Les scripts ici ne modifient ni les fichiers d’Aicha ni metrics_eval.json. Pour le calcul commun, utiliser les verdicts par identifiant du champ details et calculer le nombre de réussites sur 48 après vérification des trois groupes.
- Dans la version reçue, les deux appels charger de main dans le fichier partagé evaluer.py doivent viser respectivement `tickets/tickets_exactitude_source.json` et `tickets/tickets_hallucination.json`. Vérifier avec Aicha si elle a déjà apporté cette correction. Son appel utilise le type explication. Le pilote séparé utilise fonction ou tests comme le demande shared/FORMATS.txt.

Pour afficher les 16 demandes sans exécuter le modèle ni les réponses, lancer depuis la racine du projet :

~~~powershell
py brique5_sec_eval/code_tests/evaluer_code_tests.py --lot 16
~~~

## Étape avancée après la démonstration

Le mode de notation des réponses générées nécessite Docker avec des conteneurs Linux. Il ne lance pas le code des réponses directement sur le poste. L'image ne contient que le moteur et pytest. Le pilote envoie au conteneur éphémère les seuls fichiers nécessaires, sans monter le dépôt, avec réseau coupé, droits et ressources limités. Ce mécanisme vise des réponses pédagogiques et ne garantit pas une isolation contre du code hostile. Utiliser un environnement de test dédié. Le moteur pytest a été vérifié localement sur des exemples de confiance. Docker et la brique 4 n’étaient pas disponibles dans l’environnement de préparation.

~~~powershell
docker build -t iliacode-pytest:1 brique5_sec_eval/code_tests/moteur
py brique5_sec_eval/code_tests/evaluer_code_tests.py --lot demo --reponses brique5_sec_eval/code_tests/exemple_reponses.json
~~~

Pour le vrai modèle, vérifier d’abord que l’environnement de l’équipe permet d’importer brique4_agent.agent et que le modèle est prêt. La brique 4 ne figure pas dans l’archive reçue. Vérifier aussi que le bouclier ne bloque pas par erreur les questions de programmation. Le pilote exploite le champ texte reponse et suppose un seul bloc Python ou du Python brut. Pour le code, fournir une définition au nom attendu et ses imports éventuels. Les réponses sous forme de diff seul ne sont pas prises en charge.

~~~powershell
py brique5_sec_eval/code_tests/evaluer_code_tests.py --lot demo --agent
~~~

Remplacer demo par 16, puis 120 pour élargir le lot après validation. Chaque appel au modèle peut avoir un coût. Les sorties sont séparées dans brique5_sec_eval/results/code_tests/. Conserver les réponses brutes localement pour rejouer avec --reponses et le même lot. Ne pas publier les réponses ni l’environnement virtuel dans Git. Un incident technique interrompant une exécution doit être signalé plutôt que présenté comme une note.
