# python-spotify-tools

> **このファイルは正本（日本語版）です。**
> 英語版（参照）は [README.md](README.md) を参照してください。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/y-marui/python-spotify-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/y-marui/python-spotify-tools/actions/workflows/ci.yml)
[![Charter Check](https://github.com/y-marui/python-spotify-tools/actions/workflows/dev-charter-check.yml/badge.svg)](https://github.com/y-marui/python-spotify-tools/actions/workflows/dev-charter-check.yml)
[![GitHub Sponsors](https://img.shields.io/github/sponsors/y-marui?style=social)](https://github.com/sponsors/y-marui)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-donate-yellow.svg)](https://www.buymeacoffee.com/y.marui)

大きくなりすぎた Spotify プレイリストを利用シーン別に分割し、新しいプレイリストへ移すための個人用スクリプト。

## Setup

**1. Spotify アプリを作成**

[Spotify Developer Dashboard](https://developer.spotify.com/dashboard) でアプリを作成し、Redirect URI に `http://localhost:8888/callback` を追加する。

**2. 認証情報を設定**

認証情報は `~/.config/spotify-tools` に配置する（一度置けばどのディレクトリから実行しても読み込まれる）:

~~~sh
cp .env.example ~/.config/spotify-tools
# ~/.config/spotify-tools を編集して Client ID / Client Secret を入力
~~~

checkout 内で開発する場合は、カレントディレクトリの `.env` も使える。こちらが優先される:

~~~sh
cp .env.example .env
# .env を編集して Client ID / Client Secret を入力
~~~

**3. 依存関係をインストール**

~~~sh
uv sync
~~~

**pipx でコマンドとしてインストールする場合（任意）**

`split-playlist` / `find-duplicates` をコマンドとしてどこからでも実行したい場合は `pipx` でインストールできる:

~~~sh
pipx install .
~~~

リポジトリを編集しながら試す場合は `--editable` を付ける:

~~~sh
pipx install --editable .
~~~

## Configuration

| 変数 | 説明 |
|---|---|
| `SPOTIFY_CLIENT_ID` | Spotify アプリの Client ID |
| `SPOTIFY_CLIENT_SECRET` | Spotify アプリの Client Secret |
| `SPOTIFY_REDIRECT_URI` | OAuth コールバック URI（デフォルト: `http://localhost:8888/callback`） |

## Usage

すべてのコマンドは `--version`/`-V`（バージョン表示）・`--help`/`-h`（ヘルプ表示）に対応する。また `--install-completion` を実行すると、現在使用中のシェル（zsh/bash/fish）向けの補完設定を自動で有効化できる:

~~~sh
uv run spotify-inventory --install-completion
~~~

### split-playlist

~~~sh
uv run split-playlist
~~~

初回実行時にブラウザが開き OAuth 認証が走る。認証後はトークンがキャッシュされ、次回以降は自動更新される。キャッシュはカレントディレクトリではなく `${XDG_CACHE_HOME:-~/.cache}/spotify-tools/` に保存される（読み書き用は `oauth`、読み取り専用は `oauth-readonly`）。

**操作フロー:**

1. ソースプレイリストを番号で選択（Liked Songs も選択可）
2. 曲一覧を確認し、移動したい曲番号を入力（例: `1,3,5-8`）
3. 移動先プレイリストを選択（新規作成も可）
4. 確認後に実行

### reconcile-liked

プレイリストに既に入っている Liked Songs を削除する。既定は読み取り専用のプレビュー（読み取り専用スコープ）で、対象プレイリストには一切書き込まない。

~~~sh
uv run reconcile-liked <playlist-id>           # プレビュー
uv run reconcile-liked <playlist-id> --apply   # 確認後に削除
~~~

- URI が完全一致する曲は 1 回の確認で削除できる（`--yes` で省略可）。
- 別 URI の同一録音（ISRC で判定し、再生時間を併記）は、1 曲ずつ確認した場合のみ削除する。タイトルだけが同じ曲、リマスター、ライブ版は同一曲とみなさない。
- `--apply` では、対象が自分の所有で、Playlist Groups の保護ルールを通過する必要がある。削除直前に対象を再取得し、残すべき曲が消えていた場合はスキップし、削除後に Liked Songs を再取得して残存分を報告する。

### spotify-inventory

Spotify 上のデータを一切変更しない読み取り専用コマンド。プレイリスト一覧・曲一覧を Markdown または JSON で出力する。認証には読み取り専用スコープのみを要求する。

~~~sh
# プレイリスト一覧（Liked Songs を含む）
uv run spotify-inventory playlists
uv run spotify-inventory playlists --prefix "Work" --format json

# 指定プレイリストの曲一覧（Liked Songs は playlist_id に "liked" を指定）
uv run spotify-inventory tracks <playlist-id>
uv run spotify-inventory tracks liked --format json
~~~

### spotify-playlist

プレイリストの作成・メタデータ編集を行う書き込み系コマンド。`create` で空のプレイリストを新規作成し、`update` で既存プレイリストの名前・説明・公開状態・共同編集フラグを変更する。プレイリストの説明文そのものは Obsidian 等の外部正本で管理する想定で、このコマンドは特定のファイル形式や個人パスに依存しない。

~~~sh
# 新規作成（デフォルトは非公開）
uv run spotify-playlist create "My New Playlist" --description "説明文"
uv run spotify-playlist create "Public Mix" --public

# 既存プレイリストの更新（ID で指定、変更したい項目だけ渡す）
uv run spotify-playlist update <playlist-id> --name "New Name"
uv run spotify-playlist update <playlist-id> --description "更新後の説明" --private
~~~

- `create`・`update` とも実行前に変更内容を表示し、確認後に書き込む（`--yes` でスキップ可能。ただし `--yes` を付けない限りデフォルトは確認待ちで変更しない）
- `update` は自分が所有するプレイリストのみを対象とする。他ユーザー所有のプレイリストは拒否する
- `update` は Playlist Groups の保護設定が有効な場合、対象プレイリストが `protected`・未分類・曖昧なら拒否する
- `update` は変更対象の項目を一つも指定しない場合はエラーにして何も変更しない
- 書き込み後は再取得した実際の名前・説明・公開状態・共同編集フラグを表示して確認できるようにする。反映結果が指定内容と食い違う場合は警告を出す

`add` はトラックの URL または URI を入力順に末尾へ追加する。すでに存在する同一 URI はスキップするため、一部の追加後に失敗しても同じ引数で再実行できる。`reorder` は作品ページ順に楽章を並べるときに、同じ録音の楽章を所定の順序で連続して指定する。

~~~sh
spotify-playlist add PLAYLIST_ID 'https://open.spotify.com/track/0000000000000000000001' spotify:track:0000000000000000000002
spotify-playlist reorder PLAYLIST_ID spotify:track:0000000000000000000002 'spotify:track:0000000000000000000001@3'
~~~

`reorder` で同一 URI の特定の出現を指定するには、URL または URI に `@3` のように現在の位置（1 始まり）を付ける。位置を省略すると、明示指定がなく、まだ選ばれていない最初の出現を使う。未指定項目は元の相対順のまま末尾に置く。照合できない指定があれば書き込みを中断する。並べ替えが途中で失敗した場合、位置指定を再利用する前に現在の位置を確認する。

両コマンドとも所有者とグループ保護を確認し、変更予定を表示する。確認後、書き込み前にスナップショットを照合し、書き込み後に結果を再取得して検証する。`--yes` で確認プロンプトを省略できる。

追加時は、送信前にバッチをローカルの状態ディレクトリに記録する。再実行時は前回のバッチが一覧に反映されていることを確認してから次を書き込む。未確認のまま中断した場合は、エラーに表示された記録ファイルを削除する前に、Spotify 上でバッチの反映状況を確認する。

### reorder-by-key

プレイリストを Camelot Wheel(ハーモニックミキシング)順に並べ替える、書き込み系コマンド。1曲目のキーを起点に、残りの曲を隣接キー優先の順序に in-place で並べ替える。

Spotify Web API は2024年11月27日以降、新規アプリから Audio Features(曲のキー・BPM等)エンドポイントへのアクセスを許可していない。そのため、このコマンドはキー情報を自動取得せず、外部で調べたキーをテキストファイルとして受け取る暫定仕様になっている(例: Spotify 純正アプリの Mix 機能の画面を見て手動で書き出す)。

~~~sh
# keys.txt: プレイリストの現在の並び順と1対1で対応する Camelot キーを1行ずつ
# 例:
#   10B
#   10A
#   9B
uv run reorder-by-key <playlist-id> keys.txt
~~~

- 時計回り/反時計回りは、プレイリスト内の実際のキー分布を見て、起点からどちらの方向がより密集して収まるかを自動判定する
- 同じ Camelot 番号内ではメジャー/マイナー(relative key)を近接として扱う
- 実行前に並べ替え後の順序を表示して確認を求める(`--yes` でスキップ可能)
- Playlist Groups の必須保護設定により、対象プレイリストが保護・未分類なら拒否される

## Playlist Groups

公式APIにないプレイリストフォルダの保護境界をローカル設定で代替する機能。Spotify Web API はプレイリストをフラットな一覧で返すだけで、Spotify クライアント上の「フォルダ」情報を提供しない。そのため、フォルダによる分類・保護をローカル設定で代替する仕組みを用意している。

**設定ファイルの配置:**

~~~sh
cp spotify-tools-groups.toml.example ~/.config/spotify-tools-groups.toml
# ~/.config/spotify-tools-groups.toml を編集して自分のプレイリスト分類を記述する
~~~

このファイルは個人用マッピングのためリポジトリにはコミットしない（`~/.config/` はリポジトリの外）。

checkout 内で開発する場合は `./spotify-tools-groups.toml` も使え、こちらが優先される。

**設定例:**

~~~toml
[[playlists]]
id = "37i9dQZF1DXcBWIGoYBM5M"
group = "protected"

[[playlists]]
name = "Family Shared"
group = "protected"

[[playlists]]
name = "Winter 2026 Cleanup"
group = "future_target"
note = "Split into seasonal playlists after New Year"
~~~

**安全側に倒す挙動（フェイルセーフ）:**

- `spotify-inventory` は設定ファイルなしでも実行でき、全プレイリストを未分類として表示するため、安定したプレイリスト ID の取得に使える
- 書き込みコマンドは、空でない設定ファイルがなければ開始時に拒否される
- `protected` グループのプレイリストは移動元・移動先の両方の選択肢から除外され、実行直前にも拒否される
- `id`/`name` のどちらにも一致しない（未分類）、または複数の異なるグループに一致する（曖昧）プレイリストも同様に除外・拒否される
- 分割中に新規作成したプレイリストは「未分類」であることを理由には拒否されないが、名前が `protected` や曖昧なルールと衝突する場合は拒否される
- Liked Songs もガードの対象になる。移動元として使い続けたい場合は設定に `name = "Liked Songs"` のルールを追加すること

**検証方法・既知の制約:**

- このローカル設定と Spotify クライアント上の実際のフォルダ構造が一致しているかは自動検証できない。`uv run spotify-inventory playlists` の出力（Group 列）で意図した分類になっているか目視確認すること
- 非公式 API・Spotify クライアント内部データの解析・ブラウザ自動操作には依存しない

## Commands

| コマンド | 内容 |
|---|---|
| `make install` | 依存関係インストール（`uv sync`） |
| `make lint` | linting（`ruff check .`） |
| `make type` | 型チェック（`mypy src`） |
| `make test` | テスト実行（`pytest`） |
| `make all` | lint + type + test |

## License

MIT License — [LICENSE](LICENSE) を参照

---
*この文書には英語版 [README.md](README.md) があります。編集時は同一コミットで更新してください。*
