from tickets.validation import normaliser_reference_ticket


def test_normaliser_reference_ticket_1():
    assert normaliser_reference_ticket("ticket_42") == "TCK-00042"


def test_normaliser_reference_ticket_2():
    assert normaliser_reference_ticket(100000) == "TCK-100000"


def test_normaliser_reference_ticket_3():
    assert normaliser_reference_ticket("TCK-0") is None


def test_normaliser_reference_ticket_4():
    assert normaliser_reference_ticket(1000000) is None
