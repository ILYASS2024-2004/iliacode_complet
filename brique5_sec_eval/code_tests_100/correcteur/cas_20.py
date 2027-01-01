import pytest
from tickets.satisfaction import detecter_client_insatisfait


def test_detecter_client_insatisfait_1():
    assert detecter_client_insatisfait([5,2,1]) is True


def test_detecter_client_insatisfait_2():
    assert detecter_client_insatisfait([1]) is False


def test_detecter_client_insatisfait_3():
    assert detecter_client_insatisfait([1,3]) is False


def test_detecter_client_insatisfait_4():
    with pytest.raises(ValueError):
        detecter_client_insatisfait([],2,0)
