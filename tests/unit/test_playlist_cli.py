"""Tests for the create/update playlist CLI: confirmation flow, and the
ownership and playlist-group protection guards applied to updates."""

from typing import Any

import pytest
from spotipy import SpotifyException
from typer.testing import CliRunner

from spotify_tools import playlist, playlist_cli
from spotify_tools.groups import PlaylistRule, ProtectedPlaylistError
from spotify_tools.playlist import NotPlaylistOwnerError
from spotify_tools.playlist_cli import _run_create, _run_update, app

runner = CliRunner()


class FakeSpotify:
    """Minimal fake of the spotipy client for playlist create/update endpoints."""

    def __init__(self, playlist: dict[str, Any], user_id: str = "me") -> None:
        self._playlist = dict(playlist)
        self._user_id = user_id
        self.created: dict[str, Any] | None = None
        self.changed: dict[str, Any] | None = None

    def current_user(self) -> dict[str, Any]:
        return {"id": self._user_id}

    def current_user_playlist_create(
        self,
        name: str,
        public: bool = True,
        collaborative: bool = False,
        description: str = "",
    ) -> dict[str, Any]:
        self.created = {
            "name": name,
            "public": public,
            "collaborative": collaborative,
            "description": description,
        }
        self._playlist = {
            "id": "new-id",
            "name": name,
            "description": description,
            "public": public,
            "collaborative": collaborative,
            "owner": {"id": self._user_id},
        }
        return {"id": "new-id", "name": name}

    def playlist(self, playlist_id: str, fields: str | None = None) -> dict[str, Any]:
        return self._playlist

    def playlist_change_details(self, playlist_id: str, **kwargs: Any) -> None:
        self.changed = kwargs
        for key, value in kwargs.items():
            if value is not None:
                self._playlist[key] = value


def _playlist(
    playlist_id: str = "abc",
    name: str = "My Playlist",
    owner_id: str = "me",
    description: str = "old desc",
    public: bool = False,
    collaborative: bool = False,
) -> dict[str, Any]:
    return {
        "id": playlist_id,
        "name": name,
        "description": description,
        "public": public,
        "collaborative": collaborative,
        "owner": {"id": owner_id},
    }


def _create(
    sp: Any,
    rules: list[PlaylistRule],
    *,
    name: str = "New Playlist",
    description: str | None = None,
    public: bool = False,
    collaborative: bool = False,
    yes: bool = False,
) -> None:
    _run_create(
        sp,
        rules,
        name=name,
        description=description,
        public=public,
        collaborative=collaborative,
        yes=yes,
    )


def _update(
    sp: Any,
    rules: list[PlaylistRule],
    *,
    playlist_id: str = "abc",
    name: str | None = None,
    description: str | None = None,
    public: bool | None = None,
    collaborative: bool | None = None,
    yes: bool = False,
) -> None:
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


# --- create ---


def test_run_create_creates_playlist_after_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist())

    _create(sp, [], description="desc")  # type: ignore[arg-type]

    assert sp.created == {
        "name": "New Playlist",
        "public": False,
        "collaborative": False,
        "description": "desc",
    }


def test_run_create_cancelled_when_not_confirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "n")
    sp = FakeSpotify(_playlist())

    with pytest.raises(SystemExit) as exc_info:
        _create(sp, [])  # type: ignore[arg-type]

    assert exc_info.value.code == 0
    assert sp.created is None


def test_run_create_rejects_name_colliding_with_protected_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist())
    rules = [PlaylistRule(group="protected", name="New Playlist")]

    with pytest.raises(ProtectedPlaylistError):
        _create(sp, rules)  # type: ignore[arg-type]

    assert sp.created is None


def test_run_create_rejects_protected_name_before_prompting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Playlist Groups guard must run before the confirmation prompt,
    not after — otherwise a rejected name still shows the user a "Proceed?"
    prompt they can say yes to before hitting the (uncaught) error."""

    def _fail_if_called(_: str) -> str:
        raise AssertionError("must not prompt when the safety guard rejects")

    monkeypatch.setattr("builtins.input", _fail_if_called)
    sp = FakeSpotify(_playlist())
    rules = [PlaylistRule(group="protected", name="New Playlist")]

    with pytest.raises(ProtectedPlaylistError):
        _create(sp, rules)  # type: ignore[arg-type]

    assert sp.created is None


def test_run_create_warns_when_final_state_does_not_match(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")

    class StaleCreateSpotify(FakeSpotify):
        def current_user_playlist_create(
            self,
            name: str,
            public: bool = True,
            collaborative: bool = False,
            description: str = "",
        ) -> dict[str, Any]:
            self.created = {
                "name": name,
                "public": public,
                "collaborative": collaborative,
                "description": description,
            }
            # Simulate the API not honoring the requested public flag.
            self._playlist = {
                "id": "new-id",
                "name": name,
                "description": description,
                "public": False,
                "collaborative": collaborative,
                "owner": {"id": self._user_id},
            }
            return {"id": "new-id", "name": name}

    sp = StaleCreateSpotify(_playlist())

    with pytest.raises(SystemExit) as exc_info:
        _create(sp, [], public=True)  # type: ignore[arg-type]

    assert exc_info.value.code == 1


# --- update ---


def test_run_update_updates_after_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist())

    _update(sp, [], name="New Name")  # type: ignore[arg-type]

    assert sp.changed is not None
    assert sp.changed["name"] == "New Name"


def test_run_update_cancelled_when_not_confirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "n")
    sp = FakeSpotify(_playlist())

    with pytest.raises(SystemExit) as exc_info:
        _update(sp, [], name="New Name")  # type: ignore[arg-type]

    assert exc_info.value.code == 0
    assert sp.changed is None


def test_run_update_requires_at_least_one_field() -> None:
    sp = FakeSpotify(_playlist())

    with pytest.raises(SystemExit) as exc_info:
        _update(sp, [])  # type: ignore[arg-type]

    assert exc_info.value.code == 1
    assert sp.changed is None


def test_run_update_rejects_non_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist(owner_id="someone-else"))

    with pytest.raises(NotPlaylistOwnerError):
        _update(sp, [], name="New Name")  # type: ignore[arg-type]

    assert sp.changed is None


def test_run_update_rejects_protected_playlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist(playlist_id="abc", name="My Playlist"))
    rules = [PlaylistRule(group="protected", id="abc")]

    with pytest.raises(ProtectedPlaylistError):
        _update(sp, rules, name="New Name")  # type: ignore[arg-type]

    assert sp.changed is None


def test_run_update_rejects_unclassified_playlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist(playlist_id="abc", name="My Playlist"))
    rules = [PlaylistRule(group="active", id="other-id")]

    with pytest.raises(ProtectedPlaylistError):
        _update(sp, rules, name="New Name")  # type: ignore[arg-type]

    assert sp.changed is None


def test_run_update_rejects_ambiguous_playlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two rules match the same playlist via id and name into different
    groups, so classification is ambiguous and must be refused just like
    protected/unclassified."""
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist(playlist_id="abc", name="My Playlist"))
    rules = [
        PlaylistRule(group="active", id="abc"),
        PlaylistRule(group="future_target", name="My Playlist"),
    ]

    with pytest.raises(ProtectedPlaylistError):
        _update(sp, rules, name="New Name")  # type: ignore[arg-type]

    assert sp.changed is None


def test_run_update_warns_when_final_state_does_not_match(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")

    class StaleSpotify(FakeSpotify):
        def playlist_change_details(self, playlist_id: str, **kwargs: Any) -> None:
            self.changed = kwargs
            # Simulate the API silently not applying the change.

    sp = StaleSpotify(_playlist())

    with pytest.raises(SystemExit) as exc_info:
        _update(sp, [], name="New Name")  # type: ignore[arg-type]

    assert exc_info.value.code == 1


def test_run_update_warns_on_unrequested_field_side_effect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spotify can change a field nobody asked to touch as a side effect of
    another field (e.g. forcing public=False when collaborative is turned
    on). The verification step must catch this even though only
    "collaborative" was in the requested changes."""
    monkeypatch.setattr("builtins.input", lambda _: "y")

    class SideEffectSpotify(FakeSpotify):
        def playlist_change_details(self, playlist_id: str, **kwargs: Any) -> None:
            self.changed = kwargs
            self._playlist["collaborative"] = True
            self._playlist["public"] = False  # unrequested side effect

    sp = SideEffectSpotify(_playlist(public=True))

    with pytest.raises(SystemExit) as exc_info:
        _update(sp, [], collaborative=True)  # type: ignore[arg-type]

    assert exc_info.value.code == 1


# --- CLI wiring (typer option/argument parsing end-to-end) ---


def test_create_command_wires_options_through_to_run_create(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    sp = FakeSpotify(_playlist())
    monkeypatch.setattr("spotify_tools.playlist_cli.get_client", lambda: sp)
    monkeypatch.setattr("spotify_tools.playlist_cli.require_rules", lambda: [])

    result = runner.invoke(
        app,
        ["create", "New Playlist", "--description", "desc", "--public", "--yes"],
    )

    assert result.exit_code == 0, result.output
    assert sp.created == {
        "name": "New Playlist",
        "public": True,
        "collaborative": False,
        "description": "desc",
    }


def test_update_command_wires_tri_state_flags_through_to_run_update(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = FakeSpotify(_playlist())
    monkeypatch.setattr("spotify_tools.playlist_cli.get_client", lambda: sp)
    monkeypatch.setattr("spotify_tools.playlist_cli.require_rules", lambda: [])

    result = runner.invoke(
        app, ["update", "abc", "--private", "--no-collaborative", "--yes"]
    )

    assert result.exit_code == 0, result.output
    assert sp.changed == {
        "name": None,
        "description": None,
        "public": False,
        "collaborative": False,
    }


def test_update_command_leaves_untouched_flags_as_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Neither --public/--private nor --collaborative/--no-collaborative is
    passed, so both must reach _run_update as None (no change requested),
    not default to False."""
    sp = FakeSpotify(_playlist())
    monkeypatch.setattr("spotify_tools.playlist_cli.get_client", lambda: sp)
    monkeypatch.setattr("spotify_tools.playlist_cli.require_rules", lambda: [])

    result = runner.invoke(app, ["update", "abc", "--name", "New Name", "--yes"])

    assert result.exit_code == 0, result.output
    assert sp.changed == {
        "name": "New Name",
        "description": None,
        "public": None,
        "collaborative": None,
    }


def _uri(number: int) -> str:
    return f"spotify:track:{number:022d}"


class TrackSpotify(FakeSpotify):
    def __init__(self, uris: list[str | None]) -> None:
        super().__init__(_playlist())
        self.rows = [
            {"item": {"uri": uri} if uri else None, "added_at": str(i)}
            for i, uri in enumerate(uris)
        ]
        self.version = 0
        self.fail_after_add = False
        self.snapshot_reads: list[str] = []
        self.move_snapshot_reads: list[str] = []
        self.add_snapshot_reads: list[str] = []
        self.stale_items_once = False
        self.moves: list[tuple[int, int]] = []
        self.range_lengths: list[int] = []

    def playlist(self, playlist_id: str, fields: str | None = None) -> dict[str, Any]:
        snapshot = str(self.version)
        if fields == "snapshot_id" and self.snapshot_reads:
            snapshot = self.snapshot_reads.pop(0)
        return {**self._playlist, "snapshot_id": snapshot}

    def playlist_items(self, playlist_id: str) -> dict[str, Any]:
        if self.stale_items_once and self.version > 0:
            self.stale_items_once = False
            return {"items": [], "next": None}
        return {"items": self.rows[:2], "next": len(self.rows) > 2}

    def next(self, page: dict[str, Any]) -> dict[str, Any]:
        return {"items": self.rows[2:], "next": None}

    def playlist_add_items(self, playlist_id: str, uris: list[str]) -> dict[str, str]:
        self.rows.extend({"item": {"uri": uri}, "added_at": "new"} for uri in uris)
        self.snapshot_reads = self.add_snapshot_reads.copy()
        self.version += 1
        if self.fail_after_add:
            self.fail_after_add = False
            raise SpotifyException(503, -1, "Response lost after applying batch")
        return {"snapshot_id": str(self.version)}

    def playlist_reorder_items(
        self,
        playlist_id: str,
        range_start: int,
        insert_before: int,
        range_length: int,
        snapshot_id: str,
    ) -> dict[str, str]:
        assert snapshot_id == str(self.version)
        self.moves.append((range_start, insert_before))
        self.range_lengths.append(range_length)
        moved = self.rows[range_start : range_start + range_length]
        del self.rows[range_start : range_start + range_length]
        self.rows[insert_before:insert_before] = moved
        self.snapshot_reads = self.move_snapshot_reads.copy()
        self.version += 1
        return {"snapshot_id": str(self.version)}


def _use_track_client(monkeypatch: pytest.MonkeyPatch, sp: TrackSpotify) -> None:
    def get_client(*, retry_writes: bool) -> TrackSpotify:
        assert not retry_writes
        return sp

    monkeypatch.setattr(playlist_cli, "get_client", get_client)
    monkeypatch.setattr(playlist_cli, "require_rules", list)


def test_add_resumes_after_an_applied_batch_loses_response(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    sp = TrackSpotify([_uri(0)])
    sp.fail_after_add = True
    _use_track_client(monkeypatch, sp)
    url = "https://open.spotify.com/intl-ja/track/0000000000000000000001?si=abc"
    args = ["add", "abc", url, *(_uri(i) for i in range(102)), "--yes"]

    first = runner.invoke(app, args)
    assert first.exit_code == 1
    assert len(sp.rows) == 101

    sp.stale_items_once = True
    waits: list[float] = []
    monkeypatch.setattr(playlist, "sleep", waits.append)
    second = runner.invoke(app, args)
    assert second.exit_code == 0, second.output
    assert "Verified 1 additions and 102 total items" in second.output
    assert waits == [0.25]
    assert [row["item"]["uri"] for row in sp.rows] == [_uri(i) for i in range(102)]


def test_reorder_distinguishes_duplicate_positions_and_preserves_other_items(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), None, _uri(1), _uri(2)])
    _use_track_client(monkeypatch, sp)

    result = runner.invoke(app, ["reorder", "abc", _uri(1), f"{_uri(1)}@1", "--yes"])

    assert result.exit_code == 0, result.output
    assert [row["added_at"] for row in sp.rows] == ["2", "0", "1", "3"]
    assert "Unspecified items" in result.output
    assert "Verified the order of all 4 items" in result.output


def test_reorder_aborts_if_snapshot_changed_after_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), _uri(2)])
    _use_track_client(monkeypatch, sp)

    def confirm(prompt: str, skip: bool) -> bool:
        sp.version += 1
        return True

    monkeypatch.setattr(playlist_cli, "_confirm", confirm)
    result = runner.invoke(app, ["reorder", "abc", _uri(2)])

    assert result.exit_code == 1
    assert "Playlist changed" in result.output
    assert not sp.moves


def test_reorder_reports_unmatched_without_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), _uri(2)])
    _use_track_client(monkeypatch, sp)

    result = runner.invoke(app, ["reorder", "abc", _uri(2), _uri(3), "--yes"])

    assert result.exit_code == 1
    assert f"Unmatched: {_uri(3)}" in result.output
    assert not sp.moves


def test_reorder_uses_intermediate_order_when_metadata_is_stale(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), _uri(2), _uri(3)])
    sp.move_snapshot_reads = ["0"] * 12
    _use_track_client(monkeypatch, sp)
    waits: list[float] = []
    monkeypatch.setattr(playlist, "sleep", waits.append)

    result = runner.invoke(app, ["reorder", "abc", _uri(3), _uri(2), "--yes"])

    assert result.exit_code == 0, result.output
    assert sp.moves == [(2, 0), (2, 1)]
    assert waits == []
    assert "Verified the order of all 3 items" in result.output


def test_reorder_stops_before_next_move_on_an_unknown_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), _uri(2), _uri(3)])
    sp.move_snapshot_reads = ["external"]
    _use_track_client(monkeypatch, sp)
    waits: list[float] = []
    monkeypatch.setattr(playlist, "sleep", waits.append)

    result = runner.invoke(app, ["reorder", "abc", _uri(3), _uri(2), "--yes"])

    assert result.exit_code == 1
    assert "Playlist changed" in result.output
    assert sp.moves == [(2, 0)]
    assert waits == []


def test_reorder_stops_when_acknowledged_snapshot_does_not_become_visible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(1), _uri(2), _uri(3)])
    stale_rows = sp.rows.copy()
    sp.move_snapshot_reads = ["0"] * 25
    monkeypatch.setattr(
        sp, "playlist_items", lambda playlist_id: {"items": stale_rows, "next": None}
    )
    _use_track_client(monkeypatch, sp)
    waits: list[float] = []
    monkeypatch.setattr(playlist, "sleep", waits.append)

    result = runner.invoke(app, ["reorder", "abc", _uri(3), _uri(2), "--yes"])

    assert result.exit_code == 1
    assert "Spotify has not exposed the latest write yet" in result.output
    assert sp.moves == [(2, 0)]
    assert waits == [0.25, 0.5, 1, 2, 4, 8]


def test_add_verifies_visible_items_when_final_snapshot_is_still_stale(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    sp = TrackSpotify([])
    sp.add_snapshot_reads = ["0"] * 10
    sp.stale_items_once = True
    _use_track_client(monkeypatch, sp)
    waits: list[float] = []
    monkeypatch.setattr(playlist, "sleep", waits.append)

    result = runner.invoke(app, ["add", "abc", _uri(1), _uri(2), _uri(3), "--yes"])

    assert result.exit_code == 0, result.output
    assert "Verified 3 additions and 3 total items" in result.output
    assert sp.version == 1
    assert waits == [0.25]
    assert sp.snapshot_reads == ["0"] * 6


def test_reorder_moves_consecutive_movements_with_one_spotify_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sp = TrackSpotify([_uri(i) for i in range(1, 6)])
    _use_track_client(monkeypatch, sp)

    result = runner.invoke(app, ["reorder", "abc", _uri(3), _uri(4), _uri(5), "--yes"])

    assert result.exit_code == 0, result.output
    assert sp.moves == [(2, 0)]
    assert sp.range_lengths == [3]
    assert [row["item"]["uri"] for row in sp.rows] == [_uri(i) for i in (3, 4, 5, 1, 2)]


def test_add_does_not_resend_pending_batch_while_items_are_stale(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    sp = TrackSpotify([])
    sp.fail_after_add = True
    _use_track_client(monkeypatch, sp)
    monkeypatch.setattr(playlist, "sleep", lambda seconds: None)
    args = ["add", "abc", _uri(1), "--yes"]

    assert runner.invoke(app, args).exit_code == 1
    original = sp.playlist_items
    monkeypatch.setattr(sp, "playlist_items", lambda pid: {"items": [], "next": None})
    blocked = runner.invoke(app, args)

    assert blocked.exit_code == 1
    assert "Previous append is unconfirmed" in blocked.output
    assert sp.version == 1

    monkeypatch.setattr(sp, "playlist_items", original)
    recovered = runner.invoke(app, args)
    assert recovered.exit_code == 0, recovered.output
    assert "No tracks to add" in recovered.output
    assert sp.version == 1
