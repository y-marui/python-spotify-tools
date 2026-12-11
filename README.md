# python-spotify-tools

> **This is the reference (English) version.**
> The canonical (Japanese) version is [README-jp.md](README-jp.md).

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/y-marui/python-spotify-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/y-marui/python-spotify-tools/actions/workflows/ci.yml)
[![Charter Check](https://github.com/y-marui/python-spotify-tools/actions/workflows/dev-charter-check.yml/badge.svg)](https://github.com/y-marui/python-spotify-tools/actions/workflows/dev-charter-check.yml)
[![GitHub Sponsors](https://img.shields.io/github/sponsors/y-marui?style=social)](https://github.com/sponsors/y-marui)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-donate-yellow.svg)](https://www.buymeacoffee.com/y.marui)

Personal scripts to split an oversized Spotify playlist into new playlists organized by use case.

## Setup

**1. Create a Spotify app**

Create an app in the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and add `http://localhost:8888/callback` as a Redirect URI.

**2. Configure credentials**

Place credentials at `~/.config/spotify-tools` (loaded automatically regardless of the current directory):

~~~sh
cp .env.example ~/.config/spotify-tools
# Edit ~/.config/spotify-tools and fill in your Client ID / Client Secret
~~~

A `.env` in the current directory is also accepted and takes precedence, which is useful for checkout-local development:

~~~sh
cp .env.example .env
# Edit .env and fill in your Client ID / Client Secret
~~~

**3. Install dependencies**

~~~sh
uv sync
~~~

**Install as commands via pipx (optional)**

To run `split-playlist` / `find-duplicates` as commands from anywhere, install with `pipx`:

~~~sh
pipx install .
~~~

Add `--editable` to keep it in sync while you edit the repo:

~~~sh
pipx install --editable .
~~~

## Configuration

| Variable | Description |
|---|---|
| `SPOTIFY_CLIENT_ID` | Spotify app Client ID |
| `SPOTIFY_CLIENT_SECRET` | Spotify app Client Secret |
| `SPOTIFY_REDIRECT_URI` | OAuth callback URI (default: `http://localhost:8888/callback`) |

## Usage

Every command supports `--version`/`-V` and `--help`/`-h`. Running `--install-completion` enables shell completion (zsh/bash/fish) for the shell you're currently using:

~~~sh
uv run spotify-inventory --install-completion
~~~

### split-playlist

~~~sh
uv run split-playlist
~~~

On first run, a browser window opens for OAuth authentication. The token is cached and auto-refreshed on subsequent runs. Caches are stored in `${XDG_CACHE_HOME:-~/.cache}/spotify-tools/` (`oauth` for read/write and `oauth-readonly` for read-only access), not in the working directory.

**Workflow:**

1. Select the source playlist by number (Liked Songs can be selected too)
2. Review the track list and enter track numbers to move (e.g. `1,3,5-8`)
3. Select or create a target playlist
4. Confirm to execute

### reconcile-liked

Removes Liked Songs that a playlist already holds. The default is a read-only preview (read-only OAuth scope); the target playlist is never written to.

~~~sh
uv run reconcile-liked <playlist-id>           # preview
uv run reconcile-liked <playlist-id> --apply   # remove after confirmation
~~~

- Exact URI matches are removable after one confirmation (`--yes` skips it).
- Same recording under a different URI (matched by ISRC, shown with duration) is removed only after per-track confirmation. Title-only matches, remasters, and live versions are never treated as the same song.
- With `--apply`, the target must be owned by you and pass the Playlist Groups guard. The target is re-read right before removal, tracks whose retained copy vanished are skipped, and Liked Songs is re-read afterwards to report anything that remains.

### spotify-inventory

A read-only command that never modifies data on Spotify. Exports playlist and track listings as Markdown or JSON, and requests only read-only OAuth scopes.

~~~sh
# List playlists (includes Liked Songs)
uv run spotify-inventory playlists
uv run spotify-inventory playlists --prefix "Work" --format json

# List tracks in a playlist (use "liked" as playlist_id for Liked Songs)
uv run spotify-inventory tracks <playlist-id>
uv run spotify-inventory tracks liked --format json
~~~

### spotify-playlist

A write command to create playlists and edit their metadata. `create` makes a new empty playlist; `update` changes an existing playlist's name, description, public/private state, or collaborative flag. The description text itself is expected to be managed in an external source of truth (e.g. Obsidian); this command doesn't depend on any specific file format or personal path.

~~~sh
# Create a new playlist (private by default)
uv run spotify-playlist create "My New Playlist" --description "A description"
uv run spotify-playlist create "Public Mix" --public

# Update an existing playlist (by ID, passing only the fields to change)
uv run spotify-playlist update <playlist-id> --name "New Name"
uv run spotify-playlist update <playlist-id> --description "Updated description" --private
~~~

- Both `create` and `update` show the planned change before writing and require confirmation (skip with `--yes`; without it, the default is to wait for confirmation and not change anything)
- `update` only targets playlists owned by the current user; playlists owned by someone else are refused
- `update` is refused if the target playlist is protected, unclassified, or ambiguous under the Playlist Groups guard (when enabled)
- `update` errors out and changes nothing if no field to update is given
- After writing, it re-fetches and displays the actual name/description/public/collaborative state so you can verify the write; it warns if the result doesn't match what was requested

Use `add` to append track URLs or URIs in order. Exact URI duplicates are skipped, including when retrying after some batches were applied. Use `reorder` to put tracks in work-page order, passing each recording's movements together in the desired order.

~~~sh
spotify-playlist add PLAYLIST_ID 'https://open.spotify.com/track/0000000000000000000001' spotify:track:0000000000000000000002
spotify-playlist reorder PLAYLIST_ID spotify:track:0000000000000000000002 'spotify:track:0000000000000000000001@3'
~~~

For `reorder`, add `@3` to a URL or URI to select the item currently at playlist position 3 (one-based). Without a position, each URI selects the first unused occurrence that has no explicit position selector. Unspecified items retain their relative order at the end. Any unmatched selector aborts the write. After an interrupted reorder, check current positions before reusing explicit selectors.

Both commands enforce ownership and group protection, display their plan before confirmation, check the snapshot before writing, and verify the final result. `--yes` skips the prompt.

Before each append batch, the CLI records the pending batch in Spotify Tools’ local state directory. On a retry, it waits for those items to become visible before allowing another write. If the previous append remains unconfirmed, compare the playlist with the pending batch before clearing the journal file named in the error.

### reorder-by-key

A write command that reorders a playlist in-place into Camelot Wheel (harmonic mixing) order, starting from the first track's key and walking the rest in adjacent-key priority.

Spotify's Web API has blocked new apps from the Audio Features endpoint (track key/tempo/etc.) since 2024-11-27, so this command doesn't fetch keys itself. As a stopgap, it takes Camelot keys from an external text file instead (e.g. read off the official Spotify app's Mix feature screen and typed in by hand).

~~~sh
# keys.txt: one Camelot key per line, matching the playlist's current
# order 1:1, e.g.:
#   10B
#   10A
#   9B
uv run reorder-by-key <playlist-id> keys.txt
~~~

- Clockwise vs. counterclockwise is chosen automatically by checking which direction packs the playlist's actual keys into a tighter arc from the starting key
- Within the same Camelot number, relative major/minor keys are treated as adjacent
- Shows the planned order and asks for confirmation before writing (skip with `--yes`)
- Refused if the target playlist is protected or unclassified under the required Playlist Groups guard

## Playlist Groups

Local config that stands in for the playlist folder boundaries the official API doesn't expose, kept in `~/.config/spotify-tools-groups.toml`. Every write command refuses to start without a non-empty config file, and `protected`, unclassified, and ambiguous playlists are excluded from source and target selection.

~~~sh
cp spotify-tools-groups.toml.example ~/.config/spotify-tools-groups.toml
# Edit ~/.config/spotify-tools-groups.toml with your own playlist classification
~~~

The example config, fail-safe behavior, and known limits are described in [docs/playlist-groups.md](docs/playlist-groups.md) (Japanese).

## Commands

| Command | Description |
|---|---|
| `make install` | Install dependencies (`uv sync`) |
| `make lint` | Linting (`ruff check .`) |
| `make type` | Type checking (`mypy src`) |
| `make test` | Run tests (`pytest`) |
| `make all` | lint + type + test |

## License

MIT License — see [LICENSE](LICENSE)

---
*This document has a Japanese canonical version [README-jp.md](README-jp.md). Update both in the same commit when editing.*
