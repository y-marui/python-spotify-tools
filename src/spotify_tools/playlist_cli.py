"""CLI to create and edit Spotify playlists."""

import re
import sys
from typing import Annotated, NoReturn
from urllib.parse import urlsplit

import spotipy
import typer

from spotify_tools import __version__
from spotify_tools.auth import get_client
from spotify_tools.groups import (
    PlaylistRule,
    require_modifiable,
    require_rules,
    require_safe_new_target,
)
from spotify_tools.playlist import (
    NotPlaylistOwnerError,
    PlaylistChangedError,
    PlaylistDetails,
    PlaylistEntry,
    add_tracks,
    create_playlist,
    get_playlist_details,
    read_playlist_entries,
    require_owned_by_current_user,
    update_playlist_details,
)
from spotify_tools.reorder import apply_moves, compute_moves

# A not-yet-created playlist has no real ID, so pre-creation safety checks
# can only match group rules by name (no ID collides with this).
_NEW_PLAYLIST_ID_PLACEHOLDER = ""

app = typer.Typer(
    help="Create playlists, edit metadata, and add or reorder tracks.",
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"spotify-playlist {__version__}")
        raise typer.Exit()


@app.callback()
def _cli(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    pass


def _confirm(prompt: str, skip: bool) -> bool:
    if skip:
        return True
    return input(f"{prompt} [y/N] ").strip().lower() == "y"


def _verify_write(
    sp: spotipy.Spotify, playlist_id: str, expected: dict[str, str | bool]
) -> PlaylistDetails:
    """Re-fetch the playlist and abort with a warning if it drifted from what
    was requested — including fields nobody asked to change (e.g. Spotify
    forcing public=False as a side effect of turning on collaborative)."""
    after = get_playlist_details(sp, playlist_id)
    actual: dict[str, str | bool | None] = {
        "name": after.name,
        "description": after.description,
        "public": after.public,
        "collaborative": after.collaborative,
    }
    mismatches = {
        field: (expected_value, actual[field])
        for field, expected_value in expected.items()
        if actual[field] != expected_value
    }
    if mismatches:
        print("\nWARNING: final state doesn't match the requested change(s):")
        for field, (expected_value, actual_value) in mismatches.items():
            print(f"  {field}: expected {expected_value!r}, got {actual_value!r}")
        sys.exit(1)
    return after


def _run_create(
    sp: spotipy.Spotify,
    rules: list[PlaylistRule],
    *,
    name: str,
    description: str | None,
    public: bool,
    collaborative: bool,
    yes: bool,
) -> None:
    print("Create playlist:")
    print(f"  Name: {name}")
    print(f"  Description: {description or '(none)'}")
    print(f"  Public: {public}")
    print(f"  Collaborative: {collaborative}")

    require_safe_new_target(_NEW_PLAYLIST_ID_PLACEHOLDER, name, rules)

    if not _confirm("\nProceed?", yes):
        print("Cancelled.")
        sys.exit(0)

    playlist = create_playlist(
        sp,
        name,
        description=description,
        public=public,
        collaborative=collaborative,
    )

    expected: dict[str, str | bool] = {
        "name": name,
        "description": description or "",
        "public": public,
        "collaborative": collaborative,
    }
    after = _verify_write(sp, playlist.id, expected)
    print(f"\nCreated '{after.name}' ({after.id}).")
    print(f"  Description: {after.description or '(none)'}")
    print(f"  Public: {after.public}")
    print(f"  Collaborative: {after.collaborative}")


def _requested_changes(
    *,
    name: str | None,
    description: str | None,
    public: bool | None,
    collaborative: bool | None,
) -> dict[str, str | bool]:
    changes: dict[str, str | bool] = {}
    if name is not None:
        changes["name"] = name
    if description is not None:
        changes["description"] = description
    if public is not None:
        changes["public"] = public
    if collaborative is not None:
        changes["collaborative"] = collaborative
    return changes


def _show_update_diff(before: PlaylistDetails, changes: dict[str, str | bool]) -> None:
    print(f"Update playlist '{before.name}' ({before.id}):")
    current: dict[str, str | bool | None] = {
        "name": before.name,
        "description": before.description,
        "public": before.public,
        "collaborative": before.collaborative,
    }
    for field, new_value in changes.items():
        print(f"  {field}: {current[field]!r} -> {new_value!r}")


def _expected_after_update(
    before: PlaylistDetails, changes: dict[str, str | bool]
) -> dict[str, str | bool]:
    """Merge requested changes over the current state to get the full
    expected result, so _verify_write also catches drift in fields nobody
    asked to change."""
    return {
        "name": changes.get("name", before.name),
        "description": changes.get("description", before.description),
        "public": changes.get("public", bool(before.public)),
        "collaborative": changes.get("collaborative", before.collaborative),
    }


def _run_update(
    sp: spotipy.Spotify,
    rules: list[PlaylistRule],
    *,
    playlist_id: str,
    name: str | None,
    description: str | None,
    public: bool | None,
    collaborative: bool | None,
    yes: bool,
) -> None:
    changes = _requested_changes(
        name=name, description=description, public=public, collaborative=collaborative
    )
    if not changes:
        print(
            "No fields to update; specify at least one of --name/--description/"
            "--public/--private/--collaborative/--no-collaborative."
        )
        sys.exit(1)

    before = get_playlist_details(sp, playlist_id)
    current_user_id: str = sp.current_user()["id"]
    require_owned_by_current_user(before, current_user_id)
    require_modifiable(before.id, before.name, rules)

    _show_update_diff(before, changes)
    if not _confirm("\nProceed?", yes):
        print("Cancelled.")
        sys.exit(0)

    update_playlist_details(
        sp,
        playlist_id,
        name=name,
        description=description,
        public=public,
        collaborative=collaborative,
    )

    expected = _expected_after_update(before, changes)
    after = _verify_write(sp, playlist_id, expected)
    print(f"\nDone. '{after.name}' ({after.id}) updated.")
    print(f"  Description: {after.description or '(none)'}")
    print(f"  Public: {after.public}")
    print(f"  Collaborative: {after.collaborative}")


@app.command("create", help="Create a new playlist")
def create_command(
    name: Annotated[str, typer.Argument(help="Playlist name")],
    description: Annotated[
        str | None, typer.Option(help="Playlist description")
    ] = None,
    public: Annotated[
        bool,
        typer.Option(help="Make the playlist public (default: private)"),
    ] = False,
    collaborative: Annotated[
        bool, typer.Option(help="Make the playlist collaborative")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", help="Skip the confirmation prompt")
    ] = False,
) -> None:
    sp = get_client()
    rules = require_rules()
    _run_create(
        sp,
        rules,
        name=name,
        description=description,
        public=public,
        collaborative=collaborative,
        yes=yes,
    )


@app.command("update", help="Update an existing playlist's name/description/visibility")
def update_command(
    playlist_id: Annotated[str, typer.Argument(help="Playlist ID to update")],
    name: Annotated[str | None, typer.Option(help="New name")] = None,
    description: Annotated[str | None, typer.Option(help="New description")] = None,
    public: Annotated[
        bool | None,
        typer.Option(
            "--public/--private", help="Change visibility", show_default=False
        ),
    ] = None,
    collaborative: Annotated[
        bool | None,
        typer.Option(
            "--collaborative/--no-collaborative",
            help="Change the collaborative flag",
            show_default=False,
        ),
    ] = None,
    yes: Annotated[
        bool, typer.Option("--yes", help="Skip the confirmation prompt")
    ] = False,
) -> None:
    sp = get_client()
    rules = require_rules()
    _run_update(
        sp,
        rules,
        playlist_id=playlist_id,
        name=name,
        description=description,
        public=public,
        collaborative=collaborative,
        yes=yes,
    )


def _track_uri(value: str) -> str:
    track_id = value.removeprefix("spotify:track:")
    if track_id == value:
        try:
            url = urlsplit(value)
        except ValueError as exc:
            raise typer.BadParameter(f"Invalid Spotify track URL: {value}") from exc
        match = re.fullmatch(
            r"/(?:intl-[a-zA-Z-]+/)?track/([A-Za-z0-9]{22})/?", url.path
        )
        if url.scheme == "https" and url.netloc == "open.spotify.com" and match:
            track_id = match[1]
        else:
            raise typer.BadParameter(f"Expected a Spotify track URL or URI: {value}")
    if not re.fullmatch(r"[A-Za-z0-9]{22}", track_id):
        raise typer.BadParameter(f"Invalid Spotify track URI: {value}")
    return f"spotify:track:{track_id}"


def _authorize_track_edit(sp: spotipy.Spotify, playlist_id: str) -> PlaylistDetails:
    rules = require_rules()
    details = get_playlist_details(sp, playlist_id)
    try:
        require_owned_by_current_user(details, sp.current_user()["id"])
    except NotPlaylistOwnerError as exc:
        _track_edit_error(str(exc))
    require_modifiable(details.id, details.name, rules)
    return details


def _track_edit_error(message: str) -> NoReturn:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)


@app.command("add", help="Append tracks in the supplied order, skipping existing URIs")
def add_command(
    playlist_id: str,
    tracks: Annotated[list[str], typer.Argument(help="Ordered track URLs or URIs")],
    yes: Annotated[bool, typer.Option("--yes", help="Skip confirmation")] = False,
) -> None:
    uris = [_track_uri(track) for track in tracks]
    sp = get_client(retry_writes=False)
    details = _authorize_track_edit(sp, playlist_id)
    try:
        snapshot, before = read_playlist_entries(sp, details.id)
        existing = [entry.uri for entry in before]
        seen = set(existing)
        planned = []
        typer.echo(f"Append to '{details.name}' ({details.id}):")
        for uri in uris:
            if uri in seen:
                typer.echo(f"  Skip duplicate: {uri}")
                continue
            seen.add(uri)
            planned.append(uri)
            typer.echo(f"  Add: {uri}")
        if not planned:
            typer.echo("No tracks to add.")
            return
        if not _confirm("\nProceed?", yes):
            typer.echo("Cancelled.")
            return
        _authorize_track_edit(sp, details.id)
        final_snapshot = add_tracks(sp, details.id, planned, snapshot_id=snapshot)
        _, after = read_playlist_entries(sp, details.id, snapshot_id=final_snapshot)
    except (PlaylistChangedError, spotipy.SpotifyException) as exc:
        _track_edit_error(str(exc))
    if (
        after[: len(before)] != before
        or [e.uri for e in after[len(before) :]] != planned
    ):
        _track_edit_error("Final playlist does not match the planned additions.")
    typer.echo(f"Verified {len(planned)} additions and {len(after)} total items.")


def _track_selector(value: str) -> tuple[str, int | None]:
    track, separator, position = value.rpartition("@")
    if not separator:
        return _track_uri(value), None
    if not re.fullmatch(r"[1-9][0-9]{0,8}", position):
        raise typer.BadParameter(f"Expected a positive playlist position: {value}")
    return _track_uri(track), int(position) - 1


def _reorder_target(
    entries: list[PlaylistEntry], selectors: list[tuple[str, int | None]]
) -> tuple[list[int], list[int], list[str]]:
    # Reserve explicit positions so implicit matches cannot consume them.
    reserved = {
        pos
        for uri, pos in selectors
        if pos is not None and pos < len(entries) and entries[pos].uri == uri
    }
    selected: list[int] = []
    used: set[int] = set()
    unmatched: list[str] = []
    for uri, pos in selectors:
        if pos is None:
            pos = next(
                (
                    i
                    for i, e in enumerate(entries)
                    if e.uri == uri and i not in used and i not in reserved
                ),
                None,
            )
            label = uri
        else:
            label = f"{uri}@{pos + 1}"
        if pos is None or pos >= len(entries) or pos in used or entries[pos].uri != uri:
            unmatched.append(label)
            continue
        selected.append(pos)
        used.add(pos)
    return selected, [i for i in range(len(entries)) if i not in used], unmatched


def _show_reorder(
    entries: list[PlaylistEntry], selected: list[int], remaining: list[int]
) -> None:
    for label, positions, start in (
        ("Specified items", selected, 1),
        ("Unspecified items (kept in relative order)", remaining, len(selected) + 1),
    ):
        typer.echo(f"  {label}:")
        for target, source in enumerate(positions, start=start):
            uri = entries[source].uri or "(unavailable)"
            typer.echo(f"    {source + 1} -> {target}: {uri}")


@app.command("reorder", help="Move existing tracks to the front in the supplied order")
def reorder_command(
    playlist_id: str,
    tracks: Annotated[
        list[str],
        typer.Argument(help="Ordered track URLs or URIs, optionally with @POSITION"),
    ],
    yes: Annotated[bool, typer.Option("--yes", help="Skip confirmation")] = False,
) -> None:
    selectors = [_track_selector(track) for track in tracks]
    sp = get_client(retry_writes=False)
    details = _authorize_track_edit(sp, playlist_id)
    try:
        snapshot, before = read_playlist_entries(sp, details.id)
        selected, remaining, unmatched = _reorder_target(before, selectors)
        typer.echo(f"Reorder '{details.name}' ({details.id}):")
        _show_reorder(before, selected, remaining)
        if unmatched:
            for value in unmatched:
                typer.echo(f"  Unmatched: {value}")
            _track_edit_error("Resolve unmatched selectors before reordering.")
        original = list(range(len(before)))
        target = selected + remaining
        if original == target:
            typer.echo("Playlist is already in the requested order.")
            return
        if not _confirm("\nProceed?", yes):
            typer.echo("Cancelled.")
            return
        _authorize_track_edit(sp, details.id)
        final_snapshot = apply_moves(
            sp, details.id, compute_moves(original, target), snapshot_id=snapshot
        )
        _, after = read_playlist_entries(sp, details.id, snapshot_id=final_snapshot)
    except (PlaylistChangedError, spotipy.SpotifyException) as exc:
        _track_edit_error(str(exc))
    if after != [before[i] for i in target]:
        _track_edit_error("Final playlist order or item count does not match the plan.")
    typer.echo(f"Verified the order of all {len(after)} items.")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
