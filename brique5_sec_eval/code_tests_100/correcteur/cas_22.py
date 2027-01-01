import pytest
from tickets.satisfaction import resumer_satisfaction_par_filiale


def test_resumer_satisfaction_par_filiale_1():
    assert resumer_satisfaction_par_filiale([{"filiale":"fes","note":4},{"filiale":"FES","note":1}]) == {"FES":50}


def test_resumer_satisfaction_par_filiale_2():
    assert resumer_satisfaction_par_filiale([]) == {}


def test_resumer_satisfaction_par_filiale_3():
    with pytest.raises(ValueError):
        resumer_satisfaction_par_filiale([{"filiale":"abc","note":7}])
