"""What the surface of a file reaches, as its reader reads the declarations of its top level (see Surface): each
declaration leads to the declarations of the same file that bind a name its surface refers to, and through theirs in
turn. Worked out once over a file, each declaration's references read once, so that it costs as much as the file
declares and refers to, however the declarations refer to each other.
"""
from __future__ import annotations

from collections.abc import Sequence

from xarch.modules.rules.domain.parsed import Surface


def surfaced(surface: Sequence[Surface]) -> set[str]:
    """The names of the shapes the surface reaches from a public declaration that is no shape, or from a public shape
    they do not reach back: so that no shape counts by a reference from itself, nor a ring of shapes that refer only
    to each other, while a declaration that is no shape in a ring leads to the shapes of its ring."""
    leads = _leads(surface)
    ring, rings = _rings(leads)
    public = [False] * rings
    plain = [False] * rings
    for at, declaration in enumerate(surface):
        public[ring[at]] |= declaration.public
        plain[ring[at]] |= declaration.public and not declaration.shape
    fed = [False] * rings
    by_ring: list[list[int]] = [[] for _ in range(rings)]
    for at in range(len(surface)):
        by_ring[ring[at]].append(at)
    for at_ring in range(rings - 1, -1, -1):
        feeds = public[at_ring] or fed[at_ring]
        for at in by_ring[at_ring]:
            for to in leads[at]:
                if ring[to] != at_ring and feeds:
                    fed[ring[to]] = True
    return {declaration.name for at, declaration in enumerate(surface)
            if declaration.shape and (plain[ring[at]] or fed[ring[at]])}


def reached(surface: Sequence[Surface], used: set[str], starts: frozenset[str] | set[str] = frozenset()) -> set[str]:
    """The names of the shapes the surface reaches from its public declarations whose names are used, and from those
    whose names are starts, which lead on without being reached by being one, through any declaration of the file,
    however far, each read once."""
    leads = _leads(surface)
    found = [declaration.public and declaration.name in used for declaration in surface]
    seen = [on or declaration.public and declaration.name in starts for on, declaration in zip(found, surface)]
    waiting = [at for at, on in enumerate(seen) if on]
    while waiting:
        for to in leads[waiting.pop()]:
            found[to] = True
            if not seen[to]:
                seen[to] = True
                waiting.append(to)
    return {declaration.name for at, declaration in enumerate(surface) if found[at] and declaration.shape}


def _leads(surface: Sequence[Surface]) -> list[list[int]]:
    """The declarations each one leads to, by their place in the surface: those that bind a name it refers to."""
    binding: dict[str, list[int]] = {}
    for at, declaration in enumerate(surface):
        binding.setdefault(declaration.name, []).append(at)
    return [[to for name in declaration.refers for to in binding.get(name, ())] for declaration in surface]


def _rings(leads: list[list[int]]) -> tuple[list[int], int]:
    """The ring each declaration is in (its strongly connected component), and how many there are, each ring found
    after every ring it leads to, so that a ring's number is above those of the rings it leads to; by Tarjan's walk,
    kept on a stack of its own and never by recursion."""
    count = len(leads)
    order, low, ring = [-1] * count, [0] * count, [-1] * count
    held, stack = [False] * count, []
    seen = rings = 0
    for start in range(count):
        if order[start] != -1:
            continue
        order[start] = low[start] = seen
        seen += 1
        stack.append(start)
        held[start] = True
        walk = [(start, 0)]
        while walk:
            at, next_lead = walk[-1]
            if next_lead < len(leads[at]):
                walk[-1] = (at, next_lead + 1)
                to = leads[at][next_lead]
                if order[to] == -1:
                    order[to] = low[to] = seen
                    seen += 1
                    stack.append(to)
                    held[to] = True
                    walk.append((to, 0))
                elif held[to]:
                    low[at] = min(low[at], order[to])
                continue
            walk.pop()
            if walk:
                low[walk[-1][0]] = min(low[walk[-1][0]], low[at])
            if low[at] == order[at]:
                while True:
                    member = stack.pop()
                    held[member] = False
                    ring[member] = rings
                    if member == at:
                        break
                rings += 1
    return ring, rings
