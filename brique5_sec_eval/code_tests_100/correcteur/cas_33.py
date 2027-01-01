from facturation.achats import valider_bon_commande


def test_valider_bon_commande_1():
    assert valider_bon_commande(dict(reference="A",fournisseur="B",demandeur="C",quantite=0,prix_unitaire=3)) == ["quantite"]


def test_valider_bon_commande_2():
    assert valider_bon_commande({}) == ["reference","fournisseur","demandeur","quantite","prix_unitaire"]


def test_valider_bon_commande_3():
    assert valider_bon_commande(dict(reference="A",fournisseur="B",demandeur="C",quantite=1,prix_unitaire=3)) == []
