from tickets.validation import valider_version_application


def test_valider_version_application_1():
    assert valider_version_application("123.10.3") is True


def test_valider_version_application_2():
    assert valider_version_application("1.2") is False


def test_valider_version_application_3():
    assert valider_version_application("1234.0.0") is False


def test_valider_version_application_4():
    assert valider_version_application(None) is False
