from itertools import combinations

from anonimizzatore.core.categories import (
    ALL_PERSONAL_DATA,
    ALWAYS_ACTIVE,
    COLORS,
    GROUPS,
    LABELS_IT,
    Category,
    CategoryGroup,
    group_of,
)


def test_groups_are_disjoint():
    for a, b in combinations(GROUPS.values(), 2):
        assert not a & b


def test_groups_cover_all_but_custom():
    assert len(ALL_PERSONAL_DATA) == 17
    assert set(Category) - ALL_PERSONAL_DATA == {Category.CUSTOM}
    assert set(ALWAYS_ACTIVE) == {Category.CUSTOM}


def test_every_category_has_label_and_color():
    for category in Category:
        assert LABELS_IT[category]
        assert COLORS[category].startswith("#") and len(COLORS[category]) == 7


def test_group_of():
    assert group_of(Category.PERSON) is CategoryGroup.STRINGS
    assert group_of(Category.DATE) is CategoryGroup.NUMBERS
    assert group_of(Category.IBAN) is CategoryGroup.IDENTIFIERS
    assert group_of(Category.CUSTOM) is None
