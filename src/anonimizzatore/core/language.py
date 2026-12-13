"""Rilevamento della lingua del documento contando le parole funzionali."""

import re
from collections.abc import Iterable
from enum import StrEnum


class Language(StrEnum):
    """Lingua di un documento."""

    IT = "it"
    EN = "en"


# Escluse le parole comuni alle due lingue (a, in, i, come, so, no, me, per, era, all…).
IT_FUNCTION_WORDS = frozenset(
    """
    il lo la gli le un una uno l di del dello della dei degli delle dell da dal dallo dalla dai
    dagli dalle dall nel nello nella nei negli nelle nell sul sullo sulla sui sugli sulle sull al
    allo alla ai agli alle col coi con tra fra su e ed o od ma anche che chi cui non più meno
    molto poco questo questa questi queste quello quella quelli quelle è sono erano sia siano
    essere stato stata stati hanno ha ho abbiamo avete aveva avere fatto può possono deve devono
    si ci ne vi mi ti lui lei loro noi voi suo sua suoi sue nostro nostra vostro vostra mio mia
    tutto tutti tutte ogni quando dove perché però quindi mentre dopo prima sempre già ancora
    così se esso essa
    """.split()
)
EN_FUNCTION_WORDS = frozenset(
    """
    the an and or but of to on at by for with from into about as is are was were be been being
    have has had does did not this that these those it its he she they we you his her their our
    your which who whom whose what when where why how there here than then also only very more
    most some any each every such can could will would shall should may might must if because
    while after before over under between through during without within upon both either
    neither nor just them him us own same other another since until
    """.split()
)

_WORD = re.compile(r"[^\W\d_]+")
MAX_WORDS = 50_000  # bastano per decidere; evita di scorrere documenti enormi


def detect_language(texts: Iterable[str]) -> Language:
    """Restituisce la lingua prevalente; italiano in caso di parità o testo vuoto."""
    it = en = seen = 0
    for text in texts:
        for match in _WORD.finditer(text):
            word = match.group().casefold()
            if word in IT_FUNCTION_WORDS:
                it += 1
            elif word in EN_FUNCTION_WORDS:
                en += 1
            seen += 1
            if seen >= MAX_WORDS:
                return Language.EN if en > it else Language.IT
    return Language.EN if en > it else Language.IT
