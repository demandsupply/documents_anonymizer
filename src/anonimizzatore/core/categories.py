"""Categorie di dati personali e loro gruppi (ipotesi I1)."""

from enum import StrEnum


class Category(StrEnum):
    """Categoria di un dato da anonimizzare."""

    PERSON = "persona"
    PLACE = "luogo"
    ADDRESS = "indirizzo"
    COMPANY = "azienda"
    EMAIL = "email"
    URL = "url"
    DATE = "data"
    AMOUNT = "importo"
    QUANTITY = "quantita"
    PERCENT = "percentuale"
    PHONE = "telefono"
    IBAN = "iban"
    TAX_CODE = "codice_fiscale"
    VAT = "partita_iva"
    POSTAL_CODE = "cap"
    CARD = "carta"
    IP = "ip"
    CUSTOM = "termine_personalizzato"


class CategoryGroup(StrEnum):
    """Gruppo di categorie selezionabile in blocco."""

    STRINGS = "stringhe"
    NUMBERS = "numeri"
    IDENTIFIERS = "identificativi"


C = Category
GROUPS: dict[CategoryGroup, frozenset[Category]] = {
    CategoryGroup.STRINGS: frozenset({C.PERSON, C.PLACE, C.ADDRESS, C.COMPANY, C.EMAIL, C.URL}),
    CategoryGroup.NUMBERS: frozenset({C.DATE, C.AMOUNT, C.QUANTITY, C.PERCENT}),
    CategoryGroup.IDENTIFIERS: frozenset(
        {C.PHONE, C.IBAN, C.TAX_CODE, C.VAT, C.POSTAL_CODE, C.CARD, C.IP}
    ),
}
ALL_PERSONAL_DATA: frozenset[Category] = frozenset().union(*GROUPS.values())
# I termini personalizzati li indica l'utente: sempre attivi, fuori dai gruppi.
ALWAYS_ACTIVE: frozenset[Category] = frozenset({C.CUSTOM})


def group_of(category: Category) -> CategoryGroup | None:
    """Restituisce il gruppo della categoria, o None per i termini personalizzati."""
    return next((g for g, members in GROUPS.items() if category in members), None)


GROUP_LABELS_IT: dict[CategoryGroup, str] = {
    CategoryGroup.STRINGS: "Stringhe",
    CategoryGroup.NUMBERS: "Numeri",
    CategoryGroup.IDENTIFIERS: "Identificativi",
}

LABELS_IT: dict[Category, str] = {
    C.PERSON: "Persone",
    C.PLACE: "Luoghi",
    C.ADDRESS: "Indirizzi",
    C.COMPANY: "Aziende",
    C.EMAIL: "Email",
    C.URL: "URL",
    C.DATE: "Date",
    C.AMOUNT: "Importi",
    C.QUANTITY: "Quantità",
    C.PERCENT: "Percentuali",
    C.PHONE: "Telefoni",
    C.IBAN: "IBAN",
    C.TAX_CODE: "Codici fiscali",
    C.VAT: "Partite IVA",
    C.POSTAL_CODE: "CAP",
    C.CARD: "Carte di pagamento",
    C.IP: "Indirizzi IP",
    C.CUSTOM: "Termini personalizzati",
}

# Palette di base (piano, fase 13); i temi possono ridefinirla.
_WEB, _NUMBERS, _IDS = "#c2255c", "#d9480f", "#0c8599"
COLORS: dict[Category, str] = {
    C.PERSON: "#3b5bdb",
    C.PLACE: "#2f855a",
    C.ADDRESS: "#7048e8",
    C.COMPANY: "#b7791f",
    C.EMAIL: _WEB,
    C.URL: _WEB,
    **dict.fromkeys(GROUPS[CategoryGroup.NUMBERS], _NUMBERS),
    **dict.fromkeys(GROUPS[CategoryGroup.IDENTIFIERS], _IDS),
    C.CUSTOM: "#495057",
}
