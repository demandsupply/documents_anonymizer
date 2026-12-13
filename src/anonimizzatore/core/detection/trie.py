"""Ricerca di molte chiavi nel testo (Aho-Corasick), con ripiego in Python puro."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from anonimizzatore.core.textutils import has_word_boundaries, is_word_boundary

try:
    import ahocorasick
except ImportError:  # pragma: no cover - la ruota per Windows/3.14 esiste
    ahocorasick = None

_APOS = str.maketrans({"’": "'", "ʼ": "'"})
# apostrofi tipografici -> ASCII, ogni carattere di spaziatura -> spazio
_FOLD_TABLE = {
    **_APOS,
    **{i: " " for i in range(0x3000 + 1) if chr(i).isspace()},
}
Match = tuple[int, int, str]  # (inizio, fine, chiave)


def fold(text: str) -> str:
    """Minuscole, apostrofi ASCII e spazi uniformi, senza cambiare la lunghezza del testo."""
    low = text.lower()
    if len(low) == len(text):  # caso normale: un'unica operazione veloce
        return low.translate(_FOLD_TABLE)
    # raro (es. "İ"): carattere per carattere, lasciando invariati quelli che si allungano
    out = []
    for c in text:
        lc = c.lower()
        out.append(lc if len(lc) == 1 else c)
    return "".join(out).translate(_FOLD_TABLE)


def fold_key(key: str) -> str:
    """Chiave dell'automa: fold più spazi multipli compressi."""
    return " ".join(fold(key).split())


class _PurePythonTrie:
    """Trie a caratteri usato se pyahocorasick non è disponibile."""

    def __init__(self) -> None:
        """Crea un trie vuoto."""
        self._root: dict = {}

    def add(self, key: str) -> None:
        """Inserisce una chiave già normalizzata."""
        node = self._root
        for c in key:
            node = node.setdefault(c, {})
        node[None] = key  # None segna la fine di una chiave

    def iter(self, text: str) -> Iterator[Match]:
        """Restituisce tutte le corrispondenze che iniziano su un confine di parola."""
        for i in range(len(text)):
            if not is_word_boundary(text, i):
                continue
            node, j = self._root, i
            while j < len(text) and (node := node.get(text[j])) is not None:
                j += 1
                if None in node:
                    yield i, j, node[None]


class Automaton:
    """Insieme di chiavi cercabili nel testo a parole intere, senza distinguere le maiuscole."""

    def __init__(self, keys: Iterable[str], *, pure_python: bool = False) -> None:
        """Costruisce l'automa dalle chiavi; pure_python forza il ripiego (per i test)."""
        self._use_c = ahocorasick is not None and not pure_python
        self._impl = ahocorasick.Automaton() if self._use_c else _PurePythonTrie()
        self._keys: set[str] = set()
        for key in keys:
            k = fold_key(key)
            if k and k not in self._keys:
                self._keys.add(k)
                if self._use_c:
                    self._impl.add_word(k, k)
                else:
                    self._impl.add(k)
        if self._use_c and self._keys:
            self._impl.make_automaton()

    def __len__(self) -> int:
        """Restituisce il numero di chiavi."""
        return len(self._keys)

    def __contains__(self, key: object) -> bool:
        """Dice se la chiave, normalizzata, è presente."""
        return isinstance(key, str) and fold_key(key) in self._keys

    def iter_matches(self, text: str, *, longest_only: bool = True) -> list[Match]:
        """Trova le chiavi a parole intere; con longest_only tiene la più lunga se sovrapposte."""
        if not self._keys:
            return []
        folded = fold(text)
        if self._use_c:
            raw = ((end - len(k) + 1, end + 1, k) for end, k in self._impl.iter(folded))
        else:
            raw = self._impl.iter(folded)
        found = sorted(
            {m for m in raw if has_word_boundaries(text, m[0], m[1])},
            key=lambda m: (m[0], -m[1]),
        )
        if not longest_only:
            return found
        result: list[Match] = []
        for match in found:
            if not result or match[0] >= result[-1][1]:
                result.append(match)
        return result
