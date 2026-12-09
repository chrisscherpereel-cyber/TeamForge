"""Serious prior team conflicts reported on the survey (UI-independent).

The survey's confidential "serious prior team conflict or placement issue"
question lets a student name one classmate. Each such report is treated as a
HARD do-not-place-together constraint between the reporter and the named
classmate, exactly like an instructor-entered do-not-pair, unless the
instructor explicitly overrides that specific pair.

Why a hard rule: the question is explicitly *not* for ordinary preferences, so a
"Yes" signals a real risk (a prior breakdown, harassment, an unresolved
dispute). Placing those two students together should never happen by accident
just because it raised a score. The instructor keeps final authority: after
reviewing the description, they can override a pair (for example when the issue
has been resolved) and the optimizer then ignores that report.

Override records are stored in the formation config as
``conflict_overrides: [[reporter_name, other_name], ...]`` and are matched by
normalized name, in either order.

Everything here is instructor-only. Nothing in this module is written into
finalized team records, student views, or student-facing exports.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Set

from .ingest import name_key


def reported_conflicts(students: Iterable[dict]) -> List[Dict]:
    """Every serious-conflict report in the active roster.

    Returns one dict per reporting student:
        reporter, other (display names; other may be ""), text, key (frozenset
        of the two name keys, or None when no in-roster classmate was named),
        in_roster (bool).
    Reports naming a classmate who is not active (excluded/removed) or naming
    nobody are returned with key=None so the instructor can still review them.
    """
    students = list(students)
    by_key = {name_key(s.get("name", "")): s.get("name", "") for s in students}
    out: List[Dict] = []
    for s in students:
        if not s.get("has_concern"):
            continue
        reporter = s.get("name", "")
        other_raw = (s.get("concern_student") or "").strip()
        kr, ko = name_key(reporter), name_key(other_raw)
        in_roster = bool(ko) and ko in by_key and ko != kr
        out.append({
            "reporter": reporter,
            "other": by_key.get(ko, other_raw) if other_raw else "",
            "text": (s.get("concern_text") or "").strip(),
            "key": frozenset({kr, ko}) if in_roster else None,
            "in_roster": in_roster,
        })
    return out


def override_keys(overrides: Optional[Iterable]) -> Set[frozenset]:
    """Normalize stored override pairs to a set of frozenset name keys."""
    out: Set[frozenset] = set()
    for pair in overrides or []:
        try:
            a, b = pair
        except (TypeError, ValueError):
            continue
        ka, kb = name_key(a), name_key(b)
        if ka and kb and ka != kb:
            out.add(frozenset({ka, kb}))
    return out


def blocking_pairs(students: Iterable[dict], overrides: Optional[Iterable] = None
                   ) -> List[List[str]]:
    """Conflict pairs that are currently enforced (reported and NOT overridden),
    as [name, name] lists ready to pass to the optimizer as cannot_pairs.
    Two students reporting each other yield a single pair."""
    ov = override_keys(overrides)
    seen: Set[frozenset] = set()
    out: List[List[str]] = []
    for c in reported_conflicts(students):
        k = c["key"]
        if k is None or k in ov or k in seen:
            continue
        seen.add(k)
        out.append([c["reporter"], c["other"]])
    return out


def blocking_keys(students: Iterable[dict], overrides: Optional[Iterable] = None
                  ) -> Set[frozenset]:
    return {frozenset({name_key(a), name_key(b)})
            for a, b in blocking_pairs(students, overrides)}


def overridden_keys(students: Iterable[dict], overrides: Optional[Iterable] = None
                    ) -> Set[frozenset]:
    """Reported conflict pairs the instructor has overridden (still reported)."""
    ov = override_keys(overrides)
    return {c["key"] for c in reported_conflicts(students)
            if c["key"] is not None and c["key"] in ov}


def effective_cannot_pairs(manual_pairs, students: Iterable[dict],
                           overrides: Optional[Iterable] = None,
                           honor_conflicts: bool = True) -> List[List[str]]:
    """Instructor do-not-pair list plus enforced conflict pairs (deduplicated)."""
    pairs = [list(p) for p in (manual_pairs or [])]
    if not honor_conflicts:
        return pairs
    have = {frozenset({name_key(a), name_key(b)}) for a, b in pairs}
    for a, b in blocking_pairs(students, overrides):
        k = frozenset({name_key(a), name_key(b)})
        if k not in have:
            pairs.append([a, b])
            have.add(k)
    return pairs


def must_pair_clashes(must_pairs, students: Iterable[dict],
                      overrides: Optional[Iterable] = None) -> List[List[str]]:
    """Enforced conflict pairs that the must-be-together links force onto the
    same team (directly, or through a chain such as A-B and B-C linked while
    A and C have a conflict). These cannot both be honored, so the UI asks the
    instructor to remove the link or override the conflict."""
    block = blocking_pairs(students, overrides)
    if not block or not must_pairs:
        return []
    parent: Dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in must_pairs:
        ka, kb = name_key(a), name_key(b)
        if ka and kb:
            parent[find(ka)] = find(kb)
    return [[a, b] for a, b in block
            if name_key(a) in parent and name_key(b) in parent
            and find(name_key(a)) == find(name_key(b))]
