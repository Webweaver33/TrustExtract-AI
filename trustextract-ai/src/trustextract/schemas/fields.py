"""Field registry: the single source of truth for what we extract.

Every field has a declared type. Later stages use the type to pick the normalizer
(money / percent / date) and to decide whether exact matching can ever auto-approve it.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Tuple


class FieldType(str, Enum):
    MONEY = "money"
    PERCENT = "percent"
    DATE = "date"
    TEXT = "text"              # free text: exact matching cannot prove it
    IDENTIFIER = "identifier"  # e.g. tax year: exact string match after whitespace/case folding


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    ftype: FieldType
    description: str
    aliases: Tuple[str, ...] = ()   # lowercase labels used by the mock extractor and null-scan
    is_list: bool = False           # True for deductions / liabilities (one claim per item)

    @property
    def auto_approvable(self) -> bool:
        """Free-text fields can never be auto-approved on exact match alone."""
        return self.ftype is not FieldType.TEXT


SCALAR_FIELDS: Tuple[FieldSpec, ...] = (
    FieldSpec("taxpayer_name", "Taxpayer name", FieldType.TEXT,
              "Full name of the taxpayer or account holder.",
              ("taxpayer name", "name of taxpayer")),
    FieldSpec("tax_year", "Tax year", FieldType.IDENTIFIER,
              "The tax or assessment year the document covers.",
              ("tax year", "assessment year")),
    FieldSpec("gross_income", "Gross income", FieldType.MONEY,
              "Total income before deductions.",
              ("gross income", "total income", "gross wages", "gross salary")),
    FieldSpec("taxable_income", "Taxable income", FieldType.MONEY,
              "Income on which tax is calculated.",
              ("taxable income",)),
    FieldSpec("total_deductions", "Total deductions", FieldType.MONEY,
              "The stated total of all deductions.",
              ("total deductions",)),
    FieldSpec("tax_withheld", "Tax withheld", FieldType.MONEY,
              "Tax already withheld or deducted at source.",
              ("tax withheld", "federal tax withheld", "tax deducted at source")),
    FieldSpec("total_tax_liability", "Total tax liability", FieldType.MONEY,
              "The stated total tax owed for the year.",
              ("total tax liability", "total tax", "tax liability")),
    FieldSpec("tax_rate", "Tax rate", FieldType.PERCENT,
              "The stated tax rate (effective or applicable).",
              ("tax rate", "effective tax rate", "effective rate")),
    FieldSpec("refund_amount", "Refund amount", FieldType.MONEY,
              "Refund the taxpayer is due.",
              ("refund amount", "refund", "refund due")),
    FieldSpec("amount_due", "Amount due", FieldType.MONEY,
              "Balance the taxpayer must still pay.",
              ("amount due", "balance due", "tax due")),
    FieldSpec("filing_date", "Filing date", FieldType.DATE,
              "Date the return or document was filed.",
              ("filing date", "date filed", "date of filing")),
    FieldSpec("due_date", "Due date", FieldType.DATE,
              "Date payment or filing is due.",
              ("due date", "payment due date")),
)

LIST_FIELDS: Tuple[FieldSpec, ...] = (
    FieldSpec("deductions", "Deduction", FieldType.MONEY,
              "Individual deductions: item_label is the deduction's name, value its amount.",
              (), is_list=True),
    FieldSpec("liabilities", "Liability", FieldType.MONEY,
              "Individual liabilities or amounts owed: item_label is the name, value the amount.",
              (), is_list=True),
)

FIELD_REGISTRY: Dict[str, FieldSpec] = {f.name: f for f in SCALAR_FIELDS + LIST_FIELDS}


def is_known_field(name: str) -> bool:
    return name in FIELD_REGISTRY


def get_field(name: str) -> FieldSpec:
    try:
        return FIELD_REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown field: {name!r}") from None


def alias_index() -> Dict[str, str]:
    """Map every lowercase alias to its scalar field name."""
    return {alias: spec.name for spec in SCALAR_FIELDS for alias in spec.aliases}
