"""Riconoscimento dei nomi di persona: titoli, nome e cognome, contesto, nomi isolati."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import make_entity
from anonimizzatore.core.language import EN_FUNCTION_WORDS, IT_FUNCTION_WORDS
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import (
    Token,
    is_capitalized,
    is_sentence_start,
    normalize_key,
    tokenize,
)

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

DICTIONARY, CONTEXT = DetectionSource.DICTIONARY, DetectionSource.CONTEXT
HIGH, MEDIUM, LOW = Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW

# Particelle dei cognomi: De Luca, Dell'Acqua, Di Stefano, van der Berg.
# Le italiane contano solo con la maiuscola ("di Bergamo" è una preposizione).
PARTICLES = frozenset(
    "de del della dell' dello dei degli di da dal dalla d' lo la le li du mac mc".split()
)
LOWERCASE_PARTICLES = frozenset("van von der den ter".split())
# Parole di saluto che sono anche nomi o cognomi (Gentile, Cara): non iniziano un nome.
GREETINGS = frozenset(
    "gentile gentilissimo gentilissima caro cara egregio ciao salve buongiorno "
    "dear hi hello".split()
)
# Parole funzionali e avverbi di inizio frase che sono anche cognomi ("Ieri Giulia ha...").
FUNCTION_WORDS = (
    IT_FUNCTION_WORDS
    | EN_FUNCTION_WORDS
    | frozenset(
        "ieri oggi domani poi ora allora dunque comunque inoltre infine intanto stamattina "
        "stasera today yesterday tomorrow now".split()
    )
)
NAME_FUNCTION_WORDS = frozenset({"will", "may"})  # parole funzionali che sono anche nomi
MAX_GIVEN = 2  # nomi composti: Maria Grazia
MAX_SURNAME = 2  # cognomi doppi: Rossi Bianchi (particelle escluse dal conteggio)
MAX_TITLED = 3  # parole dopo un titolo: Dott. Mario De Luca

# Titoli prima del nome; il titolo non fa parte dell'entità.
_TITLE = re.compile(
    r"(?<!\w)(?P<t>sig\.ra|sig\.na|dott\.ssa|prof\.ssa|sigg|sig|signora|signor|dott|avv|ing|arch"
    r"|prof|geom|rag|mrs|mr|ms|dr|miss|sir)(?P<dot>\.)?(?!\w)",
    re.IGNORECASE,
)
# Espressioni dopo cui di solito segue un nome.
_CONTEXT = re.compile(
    r"(?<!\w)(?:il\s+sottoscritto|la\s+sottoscritta|gentile|gent\.(?:mo|ma)|cara|caro|egregio"
    r"|egr\.|dear|hi|firmato|signed\s+by)\s*:?\s*",
    re.IGNORECASE,
)
# Chiusura di una lettera, seguita dalla riga con la firma.
_CLOSING = re.compile(
    r"(?<!\w)(?:cordiali\s+saluti|distinti\s+saluti|saluti|in\s+fede|best\s+regards"
    r"|kind\s+regards|regards|sincerely|yours\s+sincerely)\s*,?[ \t]*\r?\n\s*",
    re.IGNORECASE,
)


class Lexicon:
    """Domande sui dizionari di nomi, cognomi e parole comuni, per la lingua del documento."""

    def __init__(self, ctx: DetectionContext) -> None:
        """Prepara i dizionari; nomi e cognomi valgono in entrambe le lingue."""
        res = ctx.resources
        self._first = [d for d in res.first_names.values()]
        self._surnames = [s for s in res.surnames.values()]
        self._common = res.common_words[ctx.language]
        self._ambiguous = res.ambiguous
        self._provinces = res.provinces

    def is_first_name(self, word: str) -> bool:
        """Dice se la parola è un nome proprio."""
        key = normalize_key(word)
        return any(key in d for d in self._first)

    def is_surname(self, word: str) -> bool:
        """Dice se la parola è un cognome."""
        key = normalize_key(word)
        return any(key in s for s in self._surnames)

    def is_common(self, word: str) -> bool:
        """Dice se la parola è una parola comune della lingua del documento."""
        return normalize_key(word) in self._common

    def is_ambiguous(self, word: str) -> bool:
        """Dice se il nome è anche una parola comune (Rosa, Bianco, May)."""
        return normalize_key(word) in self._ambiguous

    def is_major_place(self, word: str) -> bool:
        """Dice se la parola è un capoluogo di provincia (Roma, Milano)."""
        return word in self._provinces

    def is_name_like(self, word: str) -> bool:
        """Dice se la parola può far parte di un nome: nota come nome/cognome o non comune."""
        return self.is_first_name(word) or self.is_surname(word) or not self.is_common(word)


def is_particle(token: Token) -> bool:
    """Dice se il token è una particella di cognome (De, Dell', van)."""
    key = normalize_key(token.text)
    return key in LOWERCASE_PARTICLES or (key in PARTICLES and token.text[0].isupper())


def joined(text: str, a: Token, b: Token) -> bool:
    """Dice se tra due token ci sono solo spazi sulla stessa riga (o niente, dopo un'elisione)."""
    gap = text[a.end : b.start]
    if len(a.text) == 1 and a.text.isupper() and gap.startswith("."):  # iniziale: M. Rossi
        gap = gap[1:]
    return gap == "" or (len(gap) <= 3 and gap.strip(" \t") == "")


def is_initial(text: str, token: Token) -> bool:
    """Dice se il token è un'iniziale puntata (M.)."""
    return len(token.text) == 1 and token.text.isupper() and text[token.end : token.end + 1] == "."


class PersonRecognizer:
    """Nomi di persona, dalla regola più sicura (titolo) alla meno sicura (nome isolato)."""

    name = "persona"
    categories = frozenset({Category.PERSON})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Applica le quattro regole e tiene, a parità di posizione, la più sicura."""
        text, lex = block.text, Lexicon(ctx)
        tokens = tokenize(text)
        by_start = {t.start: i for i, t in enumerate(tokens)}
        found: list[tuple[int, int, Confidence, DetectionSource]] = []
        found += self._titled(text, tokens, by_start, lex)
        found += self._full_names(text, tokens, lex)
        found += self._after_context(text, tokens, by_start, lex)
        found += self._isolated(text, tokens, lex)
        kept: list[tuple[int, int, Confidence, DetectionSource]] = []
        for s, e, conf, src in found:  # le regole sono in ordine di confidenza
            if all(e <= ks or s >= ke for ks, ke, _, _ in kept):
                kept.append((s, e, conf, src))
        return [
            make_entity(block, s, e, Category.PERSON, src, conf) for s, e, conf, src in sorted(kept)
        ]

    # --- regola 1: titolo + nomi ---

    def _titled(self, text: str, tokens: list[Token], by_start: dict[int, int], lex: Lexicon):
        """Titolo (Sig., Dott.ssa, Mr) seguito da 1-3 parole maiuscole; il titolo è escluso."""
        out = []
        for m in _TITLE.finditer(text):
            title = m.group()
            # senza punto il titolo deve essere maiuscolo: "miss" e "ing" sono anche parole
            if "." not in title and not m.group("dot") and not title[0].isupper():
                continue
            i = self._next_token(text, m.end(), by_start)
            if i is None:
                continue
            end = self._name_run(text, tokens, i, MAX_TITLED, lex)
            if end is not None:
                out.append((tokens[i].start, end, HIGH, CONTEXT))
        return out

    @staticmethod
    def _next_token(text: str, pos: int, by_start: dict[int, int]) -> int | None:
        """Indice del token che inizia dopo gli spazi che seguono pos, sulla stessa riga."""
        while pos < len(text) and text[pos] in " \t":
            pos += 1
        return by_start.get(pos)

    def _name_run(
        self, text: str, tokens: list[Token], i: int, max_words: int, lex: Lexicon
    ) -> int | None:
        """Fine della sequenza di parole maiuscole da i (particelle e iniziali ammesse), o None."""
        end, words, j = None, 0, i
        while j < len(tokens) and words < max_words:
            tok = tokens[j]
            if j > i and not joined(text, tokens[j - 1], tok):
                break
            if is_particle(tok) and j + 1 < len(tokens) and joined(text, tok, tokens[j + 1]):
                if not is_capitalized(tokens[j + 1].text):
                    break
                j += 1
                continue
            if is_initial(text, tok):
                end, words, j = tok.end + 1, words + 1, j + 1
                continue
            if not is_capitalized(tok.text) or not lex.is_name_like(tok.text):
                break
            end, words, j = tok.end, words + 1, j + 1
        return end

    # --- regola 2: nome + cognome (anche cognome + nome) ---

    def _full_names(self, text: str, tokens: list[Token], lex: Lexicon):
        """Nome noto seguito da cognome, o cognome noto seguito da nome (Rossi Mario)."""
        out, i = [], 0
        while i < len(tokens):
            tok = tokens[i]
            # "Gentile Luca" è un saluto; "Then Kevin", "La Valle" iniziano con parole funzionali
            key = normalize_key(tok.text)
            if key in GREETINGS or (key in FUNCTION_WORDS and key not in NAME_FUNCTION_WORDS):
                i += 1
                continue
            span = self._forward(text, tokens, i, lex) or self._inverse(text, tokens, i, lex)
            if span is None:
                i += 1
                continue
            j, start, end = span
            words = [t.text for t in tokens[i:j] if not is_particle(t)]
            if not all(lex.is_major_place(w) for w in words):  # "Roma Milano": due capoluoghi
                out.append((start, end, MEDIUM, DICTIONARY))
            i = j
        return out

    def _cap_run(self, text: str, tokens: list[Token], i: int, n: int, test) -> int:
        """Indice dopo le parole maiuscole consecutive da i che soddisfano test (al massimo n)."""
        j = i
        while j < len(tokens) and j - i < n and is_capitalized(tokens[j].text) and test(tokens[j]):
            if j > i and not joined(text, tokens[j - 1], tokens[j]):
                break
            j += 1
        return j

    def _surname_run(self, text: str, tokens: list[Token], i: int, lex: Lexicon, strict: bool):
        """Indice dopo il cognome che inizia in i (particelle incluse), o i se non c'è."""
        j, words = i, 0
        while j < len(tokens) and words < MAX_SURNAME:
            if j > i and not joined(text, tokens[j - 1], tokens[j]):
                break
            tok = tokens[j]
            if is_particle(tok) and j + 1 < len(tokens) and joined(text, tok, tokens[j + 1]):
                j += 1
                continue
            after_particle = j > i and is_particle(tokens[j - 1])  # Dell'Acqua, De Rosa
            ok = (
                after_particle
                or lex.is_surname(tok.text)
                or (not strict and not lex.is_common(tok.text))
            )
            if not is_capitalized(tok.text) or not ok or lex.is_first_name(tok.text) and words:
                break
            j, words = j + 1, words + 1
        while j > i and is_particle(tokens[j - 1]):  # particella senza cognome dopo
            j -= 1
        return j

    def _forward(self, text: str, tokens: list[Token], i: int, lex: Lexicon):
        """Nome (anche composto) + cognome; restituisce (indice dopo, inizio, fine) o None."""
        tok = tokens[i]
        if not is_capitalized(tok.text) or not lex.is_first_name(tok.text):
            return None
        g = self._cap_run(text, tokens, i, MAX_GIVEN, lambda t: lex.is_first_name(t.text))
        if g < len(tokens) and joined(text, tokens[g - 1], tokens[g]):
            strict = lex.is_ambiguous(tok.text)  # "Rosa" vuole un cognome vero
            s = self._surname_run(text, tokens, g, lex, strict)
            if s > g:
                return s, tok.start, tokens[s - 1].end
        if g - i == 2 and lex.is_surname(tokens[g - 1].text):  # Marco Luca
            return g, tok.start, tokens[g - 1].end
        return None

    def _inverse(self, text: str, tokens: list[Token], i: int, lex: Lexicon):
        """Cognome noto + nome, frequente negli atti (Rossi Mario, ROSSI MARIO)."""
        s = self._surname_run(text, tokens, i, lex, strict=True)
        if s == i or s >= len(tokens) or not joined(text, tokens[s - 1], tokens[s]):
            return None
        g = self._cap_run(text, tokens, s, MAX_GIVEN, lambda t: lex.is_first_name(t.text))
        if g == s or lex.is_ambiguous(tokens[s].text):
            return None
        return g, tokens[i].start, tokens[g - 1].end

    # --- regola 3: contesto ---

    def _after_context(
        self, text: str, tokens: list[Token], by_start: dict[int, int], lex: Lexicon
    ):
        """Nome dopo "il sottoscritto", "Gentile", "Dear", o nella firma dopo i saluti."""
        out = []
        for m in _CONTEXT.finditer(text):
            if _TITLE.match(text, m.end()):
                continue  # "Gentile Dott.ssa Ferraro": ci pensa la regola del titolo
            i = self._next_token(text, m.end(), by_start)
            if i is not None and (end := self._name_run(text, tokens, i, 3, lex)) is not None:
                out.append((tokens[i].start, end, MEDIUM, CONTEXT))
        for m in _CLOSING.finditer(text):
            i = by_start.get(m.end())
            if i is None:
                continue
            end = self._name_run(text, tokens, i, 3, lex)
            line_end = text.find("\n", m.end())
            line = text[m.end() : len(text) if line_end < 0 else line_end]
            words = len(tokenize(line))
            # la firma è tutta la riga: 2-3 parole maiuscole e nient'altro
            if end is not None and 2 <= words <= 3 and not text[end : m.end() + len(line)].strip():
                out.append((tokens[i].start, end, MEDIUM, CONTEXT))
        return out

    # --- regola 4: nome isolato ---

    def _isolated(self, text: str, tokens: list[Token], lex: Lexicon):
        """Nome proprio noto da solo, purché non ambiguo e non parola comune a inizio frase."""
        out = []
        for tok in tokens:
            if not is_capitalized(tok.text) or not lex.is_first_name(tok.text):
                continue
            if lex.is_ambiguous(tok.text) or lex.is_major_place(tok.text):
                continue  # Rosa, Roma, Milano
            if tok.text.isupper() and len(tok.text) > 1:
                continue  # sigle: "IVA" in P.IVA
            if is_sentence_start(text, tok.start) and lex.is_common(tok.text):
                continue
            out.append((tok.start, tok.end, LOW, DICTIONARY))
        return out
