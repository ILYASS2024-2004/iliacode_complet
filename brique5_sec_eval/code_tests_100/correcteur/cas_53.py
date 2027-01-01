import pytest
from facturation.contrats import indexer_tarif


def test_indexer_tarif_1():
    assert indexer_tarif(1000,100,112) == 1050


def test_indexer_tarif_2():
    assert indexer_tarif(1000,100,95) == 1000


def test_indexer_tarif_3():
    assert indexer_tarif("1000",100,103) == 1030


def test_indexer_tarif_4():
    with pytest.raises(ValueError):
        indexer_tarif(1,0,90)
