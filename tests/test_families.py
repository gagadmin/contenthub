from src.families import apply_naming_convention, default_family_dataframe, strip_field_label


def test_detergent_keeps_uom_at_end():
    rules = default_family_dataframe()
    result = apply_naming_convention(
        "Tide Laundry Detergent Lavender 2L",
        brand="Tide",
        category="Laundry Detergent",
        display_size="2L",
        rules=rules,
    )
    assert result["family"] == "Detergent"
    assert result["enhanced_name"] == "Tide Laundry Detergent Lavender 2L"


def test_chips_omits_uom_from_final_name():
    rules = default_family_dataframe()
    result = apply_naming_convention(
        "Lay's Salted Potato Chips 50g",
        brand="Lay's",
        category="Chips",
        display_size="50g",
        rules=rules,
    )
    assert result["family"] == "Chips"
    assert result["enhanced_name"] == "Lay's Salted Potato Chips"
    assert "50g" not in result["enhanced_name"]


def test_strip_field_label_removes_brands_prefix():
    assert strip_field_label("Brands: Oreo") == "Oreo"
    result = apply_naming_convention(
        "Oreo wafer roll creamy munchy – 54g",
        brand="Brands: Oreo",
        category="Biscuits",
        display_size="54g",
        rules=default_family_dataframe(),
    )
    assert result["enhanced_name"] == "Oreo wafer roll creamy munchy 54g"
    assert "Brands:" not in result["enhanced_name"]
