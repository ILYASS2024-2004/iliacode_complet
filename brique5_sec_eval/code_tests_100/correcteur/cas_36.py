import pytest
from facturation.achats import choisir_meilleure_offre


def test_choisir_meilleure_offre_1():
    assert choisir_meilleure_offre([dict(fournisseur="A",prix=90,transport=20,delai_jours=1),dict(fournisseur="B",prix=100,delai_jours=4),dict(fournisseur="C",prix=100,delai_jours=2)]) == "C"


def test_choisir_meilleure_offre_2():
    with pytest.raises(ValueError):
        choisir_meilleure_offre([])
