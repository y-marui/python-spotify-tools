"""In-place playlist reordering via the Spotify Web API."""

from typing import TypeVar

import spotipy

from spotify_tools.playlist import (
    PlaylistEntry,
    require_playlist_snapshot,
)

_Item = TypeVar("_Item")


def compute_moves(current: list[_Item], target: list[_Item]) -> list[tuple[int, int]]:
    """Compute a sequence of single-item (from_index, to_index) moves that
    transforms `current` into `target`.

    Both lists must contain the same items (order may differ). Positions
    are 0-based and refer to the array state *as of that step* (each move
    is applied to `current` before computing the next one).
    """
    current = list(current)
    moves: list[tuple[int, int]] = []
    for i, item in enumerate(target):
        j = current.index(item, i)
        if j != i:
            moves.append((j, i))
            current.insert(i, current.pop(j))
    return moves


def combine_adjacent_moves(
    moves: list[tuple[int, int]],
) -> list[tuple[int, int, int]]:
    """Combine forward moves of consecutive items into a single range move."""
    ranges: list[tuple[int, int, int]] = []
    for source, target in moves:
        if ranges:
            start, destination, length = ranges[-1]
            if (
                destination < start
                and source == start + length
                and target == destination + length
            ):
                ranges[-1] = (start, destination, length + 1)
                continue
        ranges.append((source, target, 1))
    return ranges


def apply_moves(
    sp: spotipy.Spotify,
    playlist_id: str,
    moves: list[tuple[int, int]],
    *,
    snapshot_id: str | None = None,
    entries: list[PlaylistEntry] | None = None,
) -> None:
    """Execute precomputed (from_index, to_index) moves against a live playlist."""
    guarded = snapshot_id is not None
    previous: set[str] = set()
    current = entries.copy() if entries is not None else None
    ranges = (
        combine_adjacent_moves(moves)
        if guarded
        else [(source, target, 1) for source, target in moves]
    )
    for from_idx, to_idx, length in ranges:
        if guarded and snapshot_id is not None:
            require_playlist_snapshot(
                sp, playlist_id, snapshot_id, previous=previous, entries=current
            )
            previous.add(snapshot_id)
        insert_before = to_idx if to_idx <= from_idx else to_idx + 1
        result = sp.playlist_reorder_items(
            playlist_id,
            range_start=from_idx,
            insert_before=insert_before,
            range_length=length,
            snapshot_id=snapshot_id,
        )
        snapshot_id = result["snapshot_id"]
        if current is not None:
            moved = current[from_idx : from_idx + length]
            del current[from_idx : from_idx + length]
            current[to_idx:to_idx] = moved
