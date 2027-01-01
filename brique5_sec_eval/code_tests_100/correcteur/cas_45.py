from facturation.immobilisations import est_immobilisable


def test_est_immobilisable_1():
    assert est_immobilisable(5000,2) is True


def test_est_immobilisable_2():
    assert est_immobilisable(4999,3) is False


def test_est_immobilisable_3():
    assert est_immobilisable(6000,1) is False
