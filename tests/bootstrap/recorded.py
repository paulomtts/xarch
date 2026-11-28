"""What the tests of the recorded corpora share: where the corpora lie, an archive unpacked, and the first finding
where two lists of findings differ."""
import tarfile
from pathlib import Path

CORPORA = Path(__file__).parent / "corpora"


def archived(name: str, into: Path) -> Path:
    """The archive of that name unpacked below into."""
    with tarfile.open(CORPORA / f"{name}.tar.xz") as archive:
        archive.extractall(into, filter="data")
    return into


def first_difference(found: list[list], recorded: list[list]) -> str:
    """Where two lists of findings first differ, and how, in words; "" when they are the same."""
    for index, (one, other) in enumerate(zip(found, recorded)):
        if one != other:
            return f"finding {index} differs:\n  found:    {one}\n  recorded: {other}"
    if len(found) != len(recorded):
        extra, side = (found, "found") if len(found) > len(recorded) else (recorded, "recorded")
        beyond = extra[min(len(found), len(recorded))]
        return f"{len(found)} found and {len(recorded)} recorded; the first {side} beyond the other: {beyond}"
    return ""
