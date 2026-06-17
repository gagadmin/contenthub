from src.uom import parse_uom


def test_simple_grams():
    r = parse_uom("Potato Chips 50 gm")
    assert r.display_size == "50g"
    assert r.net_content_value == 50
    assert r.net_content_unit == "g"
    assert r.price_comparison_unit == "kg"


def test_pack_first():
    r = parse_uom("Water 6 x 200ml")
    assert r.pack_count == 6
    assert r.net_content_value == 200
    assert r.net_content_unit == "ml"
    assert r.total_content_value == 1200
    assert r.total_content_unit == "ml"
    assert r.display_size == "6 × 200ml"


def test_unit_first():
    r = parse_uom("330 ml x 6")
    assert r.pack_count == 6
    assert r.display_size == "6 × 330ml"


def test_litres():
    r = parse_uom("Juice 1.5L")
    assert r.display_size == "1.5L"
    assert r.total_content_value == 1500
    assert r.total_content_unit == "ml"
