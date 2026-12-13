"""Precisione e richiamo sul corpus annotato a mano: misura, non vincolo (fase 4)."""

import json
from collections import Counter
from pathlib import Path

import pytest

from anonimizzatore.core.language import Language

DATA = Path(__file__).parent / "data"


def load(name):
    with (DATA / name).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score(rows, analyze, language):
    """Conta veri positivi, falsi positivi e falsi negativi per categoria."""
    tp, fp, fn = Counter(), Counter(), Counter()
    misses = []
    for row in rows:
        expected = Counter((e["text"], e["category"]) for e in row["entities"])
        got = Counter(
            (e.text, str(e.category)) for e in analyze(row["text"], language=language).entities
        )
        for text, cat in expected | got:
            hit = min(expected[(text, cat)], got[(text, cat)])
            tp[cat] += hit
            fp[cat] += got[(text, cat)] - hit
            fn[cat] += expected[(text, cat)] - hit
            if expected[(text, cat)] != got[(text, cat)]:
                kind = "mancato" if expected[(text, cat)] > got[(text, cat)] else "in più"
                misses.append(f"  {kind:8} {cat:15} {text!r}")
    return tp, fp, fn, misses


def report(title, tp, fp, fn, misses):
    """Tabella testuale di precisione e richiamo per categoria."""
    lines = [f"\n== {title} ==", f"{'categoria':16}{'precisione':>11}{'richiamo':>10}{'attese':>8}"]
    for cat in sorted(set(tp) | set(fp) | set(fn)):
        p = tp[cat] / (tp[cat] + fp[cat]) if tp[cat] + fp[cat] else 1.0
        r = tp[cat] / (tp[cat] + fn[cat]) if tp[cat] + fn[cat] else 1.0
        lines.append(f"{cat:16}{p:>11.0%}{r:>10.0%}{tp[cat] + fn[cat]:>8}")
    total_tp, total_fp, total_fn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    lines.append(
        f"{'TOTALE':16}{total_tp / (total_tp + total_fp):>11.0%}"
        f"{total_tp / (total_tp + total_fn):>10.0%}{total_tp + total_fn:>8}"
    )
    return "\n".join(lines + ["differenze:"] + misses)


@pytest.mark.parametrize(
    ("name", "language"), [("annotated_it.jsonl", Language.IT), ("annotated_en.jsonl", Language.EN)]
)
def test_corpus_report(analyze, capsys, name, language):
    rows = load(name)
    assert len(rows) == 30
    text = report(name, *score(rows, analyze, language))
    with capsys.disabled():
        print(text)
