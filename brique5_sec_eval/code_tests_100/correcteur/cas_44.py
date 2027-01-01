from tickets.astreintes import langues_non_couvertes


def test_langues_non_couvertes_1():
    assert langues_non_couvertes([dict(langues=["fr","DARIJA"])]) == ["EN"]


def test_langues_non_couvertes_2():
    assert langues_non_couvertes([],["B","A"]) == ["B","A"]
