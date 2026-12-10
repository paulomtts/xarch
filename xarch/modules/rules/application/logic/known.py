"""The public names a profile accepts as only the tests' (guards.dead-code.known), and those it says something outside the
app calls (guards.dead-code.entry_points), held against what the tests-only check lists (guards.dead-code.tests_only).
An entry of either is `<file below the app>:<name>`. A name the check lists that an entry of known names is accepted
when a test names it too, one an entry of entry_points names with no test: the enforcement section names it, and it is
no longer listed. An entry is itself listed, weak, when its file defines no public class (an exception aside) or
top-level function of its name, when the check does not list that name because another file of the app names it, or,
under a language whose types match by their shape, because what its file exports that another file names reaches it by
its type (each said so), and, for known, when no test names it either (in place of what the check lists of the name), so
that the list cannot outlive what it accepts. A test names a name in its code: what it imports, and what its functions
and top-level assignments mention (an annotation written as a string included); a name only a string of a test holds is
not named. Like the check, which compares names by their spelling, an entry whose name another file spells is no longer
one no other file names.
"""
from __future__ import annotations

from collections.abc import Iterable

from xarch.kernel.violations import Violation
from xarch.modules.rules.application.logic.facts import reach_name
from xarch.modules.rules.application.logic.surfaces import reached
from xarch.modules.rules.domain.outcomes import Accepting
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.modules.rules.domain.profile import Profile
from xarch.modules.rules.domain.published import KnownName, Weak
from xarch.modules.rules.domain.rule import Facts, Read

RULE = "dead-code"
KEY = "guards.dead-code.known"
ENTRY_POINTS = "guards.dead-code.entry_points"


def accepting(listed: Iterable[Violation | Weak], facts: Facts, profile: Profile) -> Accepting:
    """What the tests-only check listed, the names the profile accepts that a test names, and those it says something
    outside the app calls, taken out, and its entries that no longer hold added after; with the check off, all of it as
    listed and nothing accepted."""
    listed = tuple(listed)
    if not profile.dead_code or not profile.tests_only:
        return Accepting(listed, ())
    places = {(item.file, item.line) for item in listed if isinstance(item, Weak)}
    tested = frozenset(name for read in facts.files if read.in_tests for name in _named(read.file))
    starts = frozenset(profile.tests_only_entry_points)
    known, stale = _held(profile.tests_only_known, KEY, places, facts, tested, starts)
    entry_points, called = _held(profile.tests_only_entry_points, ENTRY_POINTS, places, facts, None, starts)
    accepted = {(item.file, item.line) for item in (*known, *stale, *entry_points, *called)}
    return Accepting((*(item for item in listed if not (isinstance(item, Weak) and (item.file, item.line) in accepted)),
                      *stale, *called), tuple(known), tuple(entry_points))


def _held(entries: Iterable[str], key: str, places: set[tuple[str, int]], facts: Facts,
          tested: frozenset[str] | None, starts: frozenset[str]) -> tuple[list[KnownName], list[Weak]]:
    """The names the entries of a key accept, among those the check listed (places), and the entries that no longer
    hold; tested, the names the tests name, which an entry's name must be among (None: no test is needed); starts, the
    entries of entry_points, from which the surface of their files leads on (see _by_shape)."""
    accepted: list[KnownName] = []
    stale: list[Weak] = []
    for entry in entries:
        path, _, name = entry.rpartition(":")
        read = next((r for r in facts.files if not r.in_tests and "/".join(r.file.path) == path), None)
        line = _declared(read, name) if read is not None else None
        if read is None or line is None:
            stale.append(Weak(RULE, read.file.name if read is not None else f"{facts.root}/{path}", 0,
                              f"{path} defines no public class or top-level function {name}, which {key} lists "
                              f"({key})", f"drop {entry} from {key}, or name the file and the name as they are now"))
        elif (read.file.name, line) in places and (tested is None or name in tested):
            accepted.append(KnownName(read.file.name, line, name))
        elif (read.file.name, line) in places:
            stale.append(Weak(RULE, read.file.name, line, f"{name} is listed by {key} as only the tests', but no test "
                                                          f"names it either ({key})",
                              f"make it private when its own file uses it, or delete it, and drop {entry} from {key}"))
        elif _by_shape(read, name, facts, starts):
            listed = "called from outside the app" if tested is None else "only the tests'"
            stale.append(Weak(RULE, read.file.name, line, f"{name} is listed by {key} as {listed}, but what its file "
                                                          f"exports that another file of the app names reaches it by its "
                                                          f"type ({key})",
                              f"drop {entry} from {key}: the app uses it by its shape"))
        elif tested is None:
            stale.append(Weak(RULE, read.file.name, line, f"{name} is listed by {key} as called from outside the app, "
                                                          f"but another file of the app names it ({key})",
                              f"drop {entry} from {key}: the app calls it"))
        else:
            stale.append(Weak(RULE, read.file.name, line, f"{name} is listed by {key} as only the tests', but another "
                                                          f"file of the app names it ({key})",
                              f"drop {entry} from {key}: the app uses it"))
    return accepted, stale


def _named_elsewhere(read: Read, name: str, facts: Facts) -> bool:
    """Whether another file of the app, a package file aside, names a declaration of the file's, by the name the check
    reaches it by (see facts.reach_name)."""
    key = reach_name(read.steps, name, read.file)
    return any(key in fact.names for other in facts.files if not other.in_tests and not other.package
               and other is not read for fact in other.facts.get("names-mentioned", ()))


def _by_shape(read: Read, name: str, facts: Facts, starts: frozenset[str]) -> bool:
    """Whether the check did not list the name only because the surface of its file reaches it, as the check works
    it out: no other file names it, and the surface leads to it from a public declaration another file names, or from
    one an entry of starts names; never for a file with no surface."""
    if not read.file.surface or _named_elsewhere(read, name, facts):
        return False
    path = "/".join(read.file.path)
    used = {s.name for s in read.file.surface if _named_elsewhere(read, s.name, facts)}
    begun = {s.name for s in read.file.surface if f"{path}:{s.name}" in starts}
    return name in reached(read.file.surface, used, begun)


def _declared(read: Read, name: str) -> int | None:
    """The line of the class the file defines under name, an exception aside, else of its top-level function, the one
    found being public, as the language's reader says; None when the file defines neither so."""
    function = next((f.line for f in read.facts.get("function", ()) if f.name == name and "top-level" in f.traits
                     and "public" in f.traits), None)
    return next((f.line for f in read.facts.get("class", ()) if f.name == name and "public" in f.traits
                 and "exception" not in f.traits), function)


def _named(file: SourceFile) -> frozenset[str]:
    """The names a file names in its code: those it imports, and those its functions and its top-level assignments
    mention; not those only a string of it holds."""
    return frozenset({*(name for imp in file.imports for name in imp.names or ()),
                      *(name for function in file.functions for name in function.named),
                      *(name for constant in file.constants for name in constant.named)})
