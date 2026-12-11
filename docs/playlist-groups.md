---
description: Playlist Groups（公式 API にないフォルダ境界を代替するローカル設定）の設定ファイルの置き場所・設定例・フェイルセーフ挙動・既知の制約。
read_when: 書き込みコマンドの保護ガード（protected・未分類・曖昧）の挙動を確認する、または設定ファイルを用意するとき
---

# Playlist Groups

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
