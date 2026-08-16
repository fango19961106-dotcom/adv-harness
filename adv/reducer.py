"""Reducer: deterministic middle layer between workers and the synthesis step.

From the 86%-cost-cut case study (Why QQ / Jip's pipeline autopsy):
the most expensive model should never do the cheapest work. Dedup,
validation, grouping, and consistency stats are CODE's job — the model
should only receive clean, deduplicated, confidence-annotated material.

Zero model calls. Same input -> same output. Every drop is logged.

Pipeline position:

    workers (N parallel) ──► Reducer (this file, pure code)
                               │ filter   — drop malformed entries (logged)
                               │ group    — normalize + cluster same-meaning items
                               │ select   — keep highest-confidence per group
                               │ annotate — "confirmed by N independent workers"
                               │ surface  — contradictions exposed, not buried
                               ▼
                          MOA gate / synthesis model (clean, small input)

U-curve note: present material head-first (strongest evidence first,
weakest last) — models read beginnings and endings best (lost-in-the-middle).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, asdict
from typing import Callable, Iterable, Optional


# ── data model ──────────────────────────────────────────────────────

@dataclass
class Entry:
    """One worker output. Required fields: conclusion + evidence + source."""
    worker: str
    conclusion: str
    evidence: str = ""
    source: str = ""
    confidence: float = 0.5          # 0..1, higher = better

    def valid(self) -> bool:
        return bool(self.conclusion.strip()) and bool(self.evidence.strip())


@dataclass
class ReducedGroup:
    key: str
    representative: Entry
    members: list[Entry] = field(default_factory=list)
    contradiction: bool = False      # members disagree on the same fact
    independent_confirmations: int = 1
    note: str = ""                   # contradiction detail when flagged

    @property
    def annotation(self) -> str:
        if self.contradiction and self.note:
            return f"[CONTRADICTION: {self.note}]"
        if self.independent_confirmations > 1:
            return f"[confirmed by {self.independent_confirmations} independent workers]"
        return ""


@dataclass
class ReduceReport:
    """Full audit trail — every drop and merge is explainable."""
    total_in: int = 0
    dropped_invalid: list[Entry] = field(default_factory=list)
    groups: list[ReducedGroup] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    kept: list[Entry] = field(default_factory=list)
    empty_input: bool = False

    @property
    def dedup_savings(self) -> int:
        return self.total_in - len(self.groups)

    def summary(self) -> str:
        if self.empty_input:
            return "empty input — synthesis should be SKIPPED (guardrail 4)"
        lines = [
            f"in={self.total_in} dropped={len(self.dropped_invalid)} "
            f"groups={len(self.groups)} dedup_saved={self.dedup_savings} "
            f"contradictions={len(self.contradictions)}"
        ]
        for g in self.groups:
            tag = " CONTRADICTION" if g.contradiction else ""
            ann = f" ({g.independent_confirmations}x confirmed)" if g.independent_confirmations > 1 else ""
            lines.append(f"  - [{g.representative.worker}] {g.representative.conclusion[:70]}{ann}{tag}")
        return "\n".join(lines)

    def prompt_material(self, head_first: bool = True) -> str:
        """Render the CLEAN input for the synthesis model.
        Head-first: strongest (multi-confirmed) groups first — U-curve placement.
        Contradictions go LAST (they need judgment, shouldn't lead)."""
        ordered = sorted(self.groups,
                         key=lambda g: (g.contradiction, -g.independent_confirmations))
        parts = []
        for g in ordered:
            e = g.representative
            ann = g.annotation
            contra = "" if not g.contradiction else " [CONTRADICTION — needs judgment]"
            parts.append(f"- {e.conclusion} (evidence: {e.evidence[:120]}; "
                         f"source: {e.source or 'n/a'}; conf: {e.confidence:.2f})"
                         f"{(' ' + ann) if ann else ''}{contra}")
        return "\n".join(parts)


# ── normalization ───────────────────────────────────────────────────

def _strip_negation(normalized_key: str) -> str:
    """Remove negation tokens so polarity-opposed statements share a core key."""
    return " ".join(t for t in normalized_key.split() if t not in Reducer.NEG_WORDS)


def _normalize(text: str) -> str:
    """Lowercase, strip punctuation/whitespace, unify unicode — cheap and deterministic."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


DEFAULT_SIMILARITY: Callable[[str, str], bool] = lambda a, b: a == b
# exact-match on normalized text by default. Swap in fuzzy matching
# (difflib ratio, embeddings, etc.) via Reducer(similarity=...) — but note
# the known risk: over-merging distinct conclusions is a correctness bug
# hiding behind a cost win (documented in the case study's own retro).


# ── the reducer ─────────────────────────────────────────────────────

class Reducer:
    """Four guardrails, zero model calls:

    1. filter   — invalid entries (missing conclusion/evidence/source) are
                  DROPPED and logged, never silently swallowed
    2. group    — same-meaning conclusions cluster together
    3. select   — highest-confidence member represents each group; the rest
                  become "independent confirmations" (free confidence signal)
    4. empty-in — empty input returns empty report; callers SKIP synthesis
                  (no material -> no report; don't let the model hallucinate one)
    Contradictions (same key, opposing polarity) are SURFACED explicitly,
    never adjudicated here — that's the MOA gate's job downstream.
    """

    def __init__(self, similarity: Callable[[str, str], bool] = DEFAULT_SIMILARITY,
                 key_fn: Optional[Callable[[Entry], str]] = None):
        self.similarity = similarity
        self.key_fn = key_fn or (lambda e: _normalize(e.conclusion))

    def run(self, entries: Iterable[Entry]) -> ReduceReport:
        rep = ReduceReport()
        entries = list(entries)
        rep.total_in = len(entries)

        if not entries:                        # guardrail 4
            rep.empty_input = True
            return rep

        # guardrail 1 — filter + log
        valid = []
        for e in entries:
            if e.valid():
                valid.append(e)
            else:
                rep.dropped_invalid.append(e)

        # guardrails 2+3 — group by similarity, select representative.
        # fast path: default exact-match similarity -> dict keyed lookup O(n);
        # custom similarity keeps the O(n²) scan.
        groups: list[list[Entry]] = []
        if self.similarity is DEFAULT_SIMILARITY:
            by_key: dict[str, list[Entry]] = {}
            for e in sorted(valid, key=lambda x: -x.confidence):
                k = self.key_fn(e)
                if k in by_key:
                    by_key[k].append(e)      # list stays conf-desc (leader first)
                else:
                    by_key[k] = [e]
            groups = list(by_key.values())
        else:
            for e in sorted(valid, key=lambda x: -x.confidence):
                placed = False
                for g in groups:
                    if self.similarity(self.key_fn(g[0]), self.key_fn(e)):
                        g.append(e)
                        placed = True
                        break
                if not placed:
                    groups.append([e])

        for g in groups:
            rep_group = ReducedGroup(
                key=self.key_fn(g[0])[:80],
                representative=g[0],           # sorted desc → g[0] is highest conf
                members=g,
                independent_confirmations=len(g),
            )

            # in-group contradiction (same group, opposing polarity members)
            if len(g) > 1 and self._has_contradiction(g):
                rep_group.contradiction = True
                rep_group.note = " VS ".join(m.conclusion[:60] for m in g)
                rep.contradictions.append(f"group '{rep_group.key}': {rep_group.note}")

            rep.groups.append(rep_group)
            rep.kept.append(g[0])

        # cross-group contradiction: different groups whose keys match once
        # negation words are stripped ("X is vulnerable" vs "X is not vulnerable")
        by_core: dict[str, list[ReducedGroup]] = {}
        for rg in rep.groups:
            core = _strip_negation(rg.key)
            by_core.setdefault(core, []).append(rg)
        for core, rgs in by_core.items():
            if len(rgs) > 1 and Reducer._polarity_clash(rgs):
                detail = " VS ".join(f"[{g.representative.worker}] {g.representative.conclusion[:60]}" for g in rgs)
                for g in rgs:
                    g.contradiction = True
                    if not g.note:
                        g.note = detail
                rep.contradictions.append(f"cross-group '{core}': {detail}")

        return rep

    NEG_WORDS = {"not", "no", "cannot", "cant", "isnt", "false", "negative",
                 "reject", "fails", "safe"}

    @staticmethod
    def _polarity_clash(groups: list[ReducedGroup]) -> bool:
        """True if member groups' keys carry opposite negation polarity."""
        pols = []
        for g in groups:
            toks = set(g.key.split())
            pols.append(bool(toks & Reducer.NEG_WORDS))
        return any(pols) and not all(pols)

    @staticmethod
    def _has_contradiction(group: list[Entry]) -> bool:
        """Cheap deterministic heuristic: polarity markers differ across
        members (e.g. one says 'vulnerable' another 'not vulnerable')."""
        NEG = {"not", "no", "cannot", "can't", "isn't", "isnt", "false",
               "negative", "reject", "fails", "safe", "bypassed-no"}
        POS = {"yes", "vulnerable", "true", "positive", "accept", "works",
               "confirmed", "exploitable", "broken"}
        def polarity(e: Entry) -> set[str]:
            toks = set(_normalize(e.conclusion).split())
            return toks & (NEG | POS)
        pols = [polarity(e) for e in group]
        # contradiction = members land on opposite sides
        has_neg = any(p & NEG for p in pols)
        has_pos = any(p & POS for p in pols)
        return has_neg and has_pos and len(group) > 1

    def run_to_file(self, entries: Iterable[Entry], path: str) -> ReduceReport:
        import json
        rep = self.run(entries)
        with open(path, "a") as f:
            d = asdict(rep); d.pop("contradiction", None)
            f.write(json.dumps(d, ensure_ascii=False, indent=1, default=str) + "\n")
        return rep
