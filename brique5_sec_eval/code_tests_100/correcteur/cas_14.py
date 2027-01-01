import pytest
from facturation.budget import projeter_depense_annuelle


def test_projeter_depense_annuelle_1():
    assert projeter_depense_annuelle(3000,4) == 9000


def test_projeter_depense_annuelle_2():
    assert projeter_depense_annuelle("120",12) == 120


def test_projeter_depense_annuelle_3():
    with pytest.raises(ValueError):
        projeter_depense_annuelle(1,0)


def test_projeter_depense_annuelle_4():
    with pytest.raises(ValueError):
        projeter_depense_annuelle(1,13)
