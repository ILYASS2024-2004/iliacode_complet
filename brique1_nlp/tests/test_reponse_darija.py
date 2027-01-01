import pytest

from brique1_nlp.reponse_darija import AVIS, est_darija, finaliser, preparer


@pytest.mark.parametrize("texte", [
    "Explique cette fonction.",
    "Please wash the data.",
    "اشرح ماذا تفعل هذه الدالة.",
    "Explain `chno = 1`",
])
def test_les_autres_langues_passent_telles_quelles(texte):
    assert not est_darija(texte)
    assert preparer(texte) == texte
    assert finaliser(texte, "ok") == "ok"


@pytest.mark.parametrize("texte, debut", [
    ("3afak chre7 liya had la fonction `def carre(x): return x * x`", "Explique"),
    ("chno katdir had la fonction\n```python\ndef f(): pass\n```", "Explique"),
    ("kteb liya tests l `def f(): pass`", "Écris des tests"),
])
def test_darija_avec_code_devient_une_demande_francaise(texte, debut):
    envoi = preparer(texte)
    assert envoi.startswith(debut)
    assert "def " in envoi and "liya" not in envoi and "had " not in envoi
    assert finaliser(texte, "ok") == AVIS + "ok"


@pytest.mark.parametrize("texte", [
    "chno l far9 bin list w tuple f python?",
    "3afak goul liya chno hiya la boucle for",
    "3afak 9ad had `def f(): pass`",
])
def test_darija_non_prise_en_charge_demande_de_reformuler(texte):
    assert preparer(texte) is None
