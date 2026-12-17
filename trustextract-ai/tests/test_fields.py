from trustextract.schemas import (
    FIELD_REGISTRY,
    LIST_FIELDS,
    SCALAR_FIELDS,
    FieldType,
    alias_index,
    get_field,
    is_known_field,
)


def test_registry_names_unique_and_complete():
    names = [f.name for f in SCALAR_FIELDS + LIST_FIELDS]
    assert len(names) == len(set(names))
    assert set(names) == set(FIELD_REGISTRY)
    assert {"gross_income", "tax_rate", "filing_date", "deductions", "liabilities"} <= set(names)


def test_list_fields_flagged_and_scalars_not():
    assert all(f.is_list for f in LIST_FIELDS)
    assert not any(f.is_list for f in SCALAR_FIELDS)


def test_free_text_is_never_auto_approvable():
    assert get_field("taxpayer_name").auto_approvable is False
    for name in ("gross_income", "tax_rate", "filing_date", "tax_year"):
        assert get_field(name).auto_approvable is True


def test_types_declared():
    assert get_field("tax_rate").ftype is FieldType.PERCENT
    assert get_field("filing_date").ftype is FieldType.DATE
    assert get_field("gross_income").ftype is FieldType.MONEY


def test_aliases_are_lowercase_and_unambiguous():
    index = alias_index()
    total = sum(len(f.aliases) for f in SCALAR_FIELDS)
    assert len(index) == total  # no alias claimed by two fields
    assert all(a == a.lower() for a in index)


def test_lookup_helpers():
    assert is_known_field("gross_income") and not is_known_field("crypto_gains")
    try:
        get_field("nope")
        raise AssertionError("expected KeyError")
    except KeyError:
        pass
