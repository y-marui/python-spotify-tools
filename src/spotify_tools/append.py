"""Recover ambiguous playlist appends without sending the same batch twice."""

import json
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO

import spotipy

from spotify_tools.playlist import (
    PlaylistChangedError,
    PlaylistEntry,
    read_playlist_entries,
    require_playlist_snapshot,
    verify_playlist_entries,
)


def _lock(file: BinaryIO) -> None:
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def append_journal(playlist_id: str) -> Iterator[Path]:
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    directory = state / "spotify-tools" / "playlist-appends"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = sha256(playlist_id.encode()).hexdigest()
    with (directory / f"{key}.lock").open("a+b") as lock:
        try:
            _lock(lock)
        except OSError as exc:
            raise PlaylistChangedError(
                "Another add command holds this playlist lock."
            ) from exc
        yield directory / f"{key}.json"


def recover_append(
    sp: spotipy.Spotify, playlist_id: str, journal: Path
) -> tuple[str, list[PlaylistEntry]]:
    if not journal.exists():
        return read_playlist_entries(sp, playlist_id)
    pending = json.loads(journal.read_text(encoding="utf-8"))
    start, uris = pending["start"], pending["uris"]
    try:
        state = verify_playlist_entries(
            sp,
            playlist_id,
            lambda entries: [e.uri for e in entries[start : start + len(uris)]] == uris,
        )
    except PlaylistChangedError as exc:
        raise PlaylistChangedError(
            f"Previous append is unconfirmed. Check Spotify before clearing {journal}."
        ) from exc
    journal.unlink()
    return state


def append_verified(
    sp: spotipy.Spotify,
    playlist_id: str,
    journal: Path,
    snapshot: str,
    before: list[PlaylistEntry],
    planned: list[str],
) -> int:
    previous: set[str] = set()
    for offset in range(0, len(planned), 100):
        batch = planned[offset : offset + 100]
        require_playlist_snapshot(
            sp, playlist_id, snapshot, previous=previous, entries=before
        )
        temporary = journal.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump({"start": len(before), "uris": batch}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(journal)
        try:
            result = sp.playlist_add_items(playlist_id, batch)
        except spotipy.SpotifyException as exc:
            if exc.http_status in {400, 401, 403, 404, 429}:
                journal.unlink()
            raise
        _, before = verify_playlist_entries(
            sp,
            playlist_id,
            lambda entries: (
                entries[: len(before)] == before
                and [entry.uri for entry in entries[len(before) :]] == batch
            ),
        )
        journal.unlink()
        previous.add(snapshot)
        snapshot = result["snapshot_id"]
    return len(before)
