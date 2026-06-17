from src.barcode_utils import calculate_check_digit_without_check_digit, digits_only, is_valid_gtin, normalize_gtin14


def test_digits_only():
    assert digits_only(" 5 449-000000996 ") == "5449000000996"


def test_ean13_valid():
    assert is_valid_gtin("5449000000996") is True


def test_upca_valid():
    assert is_valid_gtin("036000291452") is True


def test_normalize_gtin14():
    assert normalize_gtin14("5449000000996") == "05449000000996"


def test_check_digit():
    assert calculate_check_digit_without_check_digit("544900000099") == 6
