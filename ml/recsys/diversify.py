"""Company diversification of the top-N list (FR-E-05, design §7.6)."""

from __future__ import annotations

from typing import Callable, Sequence, TypeVar

T = TypeVar("T")


def diversify(ranked: Sequence[T], n: int, k: int, company_of: Callable[[T], int]) -> list[T]:
    """Greedy: walk the ranked list and take an item unless its company already has k items.

    If that leaves fewer than n items, the cap is relaxed by adding the skipped items in rank
    order. The result keeps the original rank order.
    """
    chosen: list[int] = []  # positions in `ranked`
    overflow: list[int] = []
    per_company: dict[int, int] = {}
    for pos, item in enumerate(ranked):
        if len(chosen) == n:
            break
        c = company_of(item)
        if per_company.get(c, 0) < k:
            chosen.append(pos)
            per_company[c] = per_company.get(c, 0) + 1
        else:
            overflow.append(pos)
    for pos in overflow:
        if len(chosen) == n:
            break
        chosen.append(pos)
    return [ranked[pos] for pos in sorted(chosen)]
