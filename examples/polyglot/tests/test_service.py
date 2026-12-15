from backend.service import total

def test_total():
    assert total(2) == 20
