from facturation.achats import controler_trois_voies


def test_controler_trois_voies_1():
    assert controler_trois_voies(dict(quantite=2,prix_unitaire=100),2,dict(quantite=2,prix_unitaire=102)) == []


def test_controler_trois_voies_2():
    assert controler_trois_voies(dict(quantite=2,prix_unitaire=100),3,dict(quantite=4,prix_unitaire=103)) == ["QUANTITE_FACTUREE_NON_RECUE","LIVRAISON_EXCEDENTAIRE","PRIX_SUPERIEUR_A_LA_COMMANDE"]
