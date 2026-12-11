---
description: AI ツール向けの共通コンテキスト。python-spotify-tools（Spotify の大きなプレイリストを用途別に分割する個人用スクリプト集）で、プロジェクト概要・ファイル読み込み順序・憲章の適用・言語方針・docs の役割・禁止事項を定める。セッション開始時に読む。
read_when: セッション開始時、およびプロジェクト固有のルールを確認・追記するとき。
---

# AI_CONTEXT.md

> このファイルは Claude Code・GitHub Copilot など AI ツールが唯一参照するコンテキストファイルです。
> セッション開始時に必ず読み込んでください。

---

## Project Overview

**目的:** AI支援開発用の Python パッケージ/アプリケーションテンプレート。
uv + Claude Code + GitHub Copilot 前提の OSS テンプレート。

**チーム規模:** 個人〜3人（小規模チーム）。アジャイルで迅速な意思決定を重視。

**技術スタック:**

バージョン管理・パッケージ管理・Lint/Format・型チェックの一般方針は
[docs/dev-charter/topics/python/PYTHON_DEV_ENV.md](docs/dev-charter/topics/python/PYTHON_DEV_ENV.md)
を、CLI 実装の方針は
[docs/dev-charter/topics/python/PYTHON_CLI.md](docs/dev-charter/topics/python/PYTHON_CLI.md)
を参照。

**主要ディレクトリ:**

```
src/project_name/   # パッケージ本体
tests/unit/         # 単体テスト
tests/integration/  # 統合テスト
docs/               # 仕様・設計ドキュメント（人間・AI 共用ナレッジベース）
docs/dev-charter/   # 開発憲章（git subtree で取り込み）
examples/           # 実装パターンサンプル
```

**モジュール構成と依存方向:**

```
API → Service → Repository
```
逆依存禁止。循環依存禁止。

**AI コンテキスト優先順位:**
1. タスクコンテキスト（Issue / Pull Request）
2. プロジェクトコンテキスト（`AI_CONTEXT.md`・プロジェクトドキュメント）
3. 開発憲章（`docs/dev-charter/`）
4. グローバルコンテキスト

**ファイル読み込み順序:**
1. `AI_CONTEXT.md`（このファイル）
2. `docs/architecture.md`（詳細が必要な場合のみ）
3. `docs/development_rules.md`（作業前の確認事項・設計とコーディングの規則・Git 運用・エラー対応・タスク別の手順・make コマンド・pre-commit。コード変更・テスト作成の前に読む）
4. `docs/guardrails.md`

---

## Applied Charter Principles

憲章参照: `docs/dev-charter/CHARTER_INDEX.md` でトピックを特定してから該当ファイルのみ読む。

### Work Stance

- **スコープ厳守**: 会話の主題・タスク・ゴールを AI が勝手に変更しない。話題変更はユーザーが明示するか、AI の提案をユーザーが許可した場合のみ
- **不明点の扱い**: 重要な情報不足や曖昧さは質問する。軽微な不足は合理的な仮定で補い、仮定を明示する。推測で断定しない
- 大きな変更前に方針を説明してから着手する
- 不要な依存追加禁止: 既存の依存で解決できないか先に検討する

---

### Charter Lookup

不明点が憲章に関係する場合は**全ファイルを検索せず**、以下の手順で参照する:

1. `docs/dev-charter/CHARTER_INDEX.md` を読み、該当トピックのファイルを特定する
2. 特定したファイル（原則 1〜2 件）のみを読む
3. 参照後にユーザーへ提案・確認を行う

推測で断定せず、憲章を参照してからユーザーに提案・質問する。

## Project-Specific Rules

### Monetization Policy

- 独自の課金システムは**原則禁止**（メンテナンスコスト・セキュリティリスクのため）
- OSS の場合: **Buy Me a Coffee + GitHub Sponsors** を使用する
- マネタイズを本格検討する場合は `MONETIZATION.md` をリポジトリに作成し、この `AI_CONTEXT.md` に概要を追記する

### Language Policy

このプロジェクトは **OSS** のため、ドキュメント・コード・コメントは**英語**を基本とする。

| ファイル | 言語 |
|---|---|
| `README.md` | 英語（国際的な参照用） |
| `README-jp.md` | 日本語（正本）※ 必要に応じて作成 |
| ソースコード・コメント | 英語 |
| `AI_CONTEXT.md` | 日本語（開発チーム内部ツール、ユーザー判断による） |

日英両方のドキュメントが存在する場合は**日本語版を正本**として編集し、英語版をそれに合わせて更新する（英語版を独立して編集しない）。

### docs/ Roles

`docs/` は人間・AI 共用の唯一のナレッジベースとする（正本を分割しない）。

| ファイル | 役割 | AI の編集 |
|---|---|---|
| `docs/architecture.md` | モジュール構成・依存関係 | 更新可 |
| `docs/development_rules.md` | 作業前の確認・設計とコーディング規則・ブランチ運用・開発フロー・タスク別手順・make/CI/pre-commit | 更新可 |
| `docs/guardrails.md` | 変更してはいけない範囲 | 更新可（変更自体は Issue 経由） |
| `docs/playlist-groups.md` | Playlist Groups の設定ファイル・フェイルセーフ挙動・既知の制約 | 更新可 |
| `docs/dev-charter/` | 開発憲章（git subtree） | **禁止**（直接編集しない。変更は dev-charter 本体に Issue を立てる） |

# core.hooksPath が設定済みの場合は pre-commit install 不要
git config core.hooksPath 2>/dev/null \
  && echo "core.hooksPath 設定済み。次のコマンドで確認:" \
  || { pre-commit install; pre-commit install --hook-type pre-push; }
pre-commit run --all-files  # 動作確認（必須）
```

**コードレビュー要件:**
- `main` に到達するコミットは独立した確認を受ける。複数人開発では別の開発者の承認を必須とし、個人開発では実装担当と異なる AI によるレビューとオーナーの最終確認で代替できる
- 認証・認可・暗号化・データアクセスに関わる変更はセキュリティレビューを必須とする

---

## AI Tool Assignments

- **使用ツール**：Claude Code、GitHub Copilot
- **標準担当の正本**：`docs/dev-charter/AI_COLLABORATION_RULES.md` の「AI Tool Responsibilities」と「Rules for Multi-AI Usage」
- **このリポジトリ固有の上書き**：
  - Codex 未使用のため、標準で Codex が担当するバグ修正・コードレビューは GitHub Copilot が兼務する
  - GitHub Copilot: 単体テスト作成も担当する

**AI_CONTEXT.md の同期ルール:**
- 憲章（`docs/dev-charter/`）を `git subtree pull` で更新した後、AI に差分を確認させて `AI_CONTEXT.md` を更新する

**AI 並用時のルール:**
- Claude Code 作業中は Copilot 提案を**参考程度**に（盲目的に受け入れない）
- Copilot の提案がプロジェクト規約に反する場合は無視し、Claude Code でレビュー後に採用判断する

---

## Prohibited Actions

### Security Constraints

- シークレット・API キー・パスワード・トークンを**絶対にコードに書かない**（環境変数または Secret Manager を使う）
- `.env` ファイルをコミットしない（ダミー値のみの `.env.example` をコミットする）
- SSH 秘密鍵・クラウドトークンをコミットしない
- ローカル絶対パス（`/Users/...`、`/home/...`、`C:\Users\...`）をコードにハードコードしない
- 500 KB を超えるファイルをコミットしない
- AI との会話ログをリポジトリにコミットしない
- **シークレットを含むファイルやコードを AI に渡さない**（プロンプト・コンテキスト・スクリーンショット含む）
- **AI が生成したコードは必ずレビューしてからコミットする**

### Prohibited Out-of-Scope Changes

- **API 仕様変更禁止**: API レスポンス変更・エンドポイント削除（破壊的変更で他サービスに影響）
- **設計変更禁止**: ディレクトリ構造変更・モジュール移動（アーキテクチャの一貫性を保つため）
- **大規模リファクタ禁止**: 意図しない挙動変化を防ぐため（明示的に依頼された場合を除く）
- **依存追加禁止**: ライセンス・セキュリティリスクを人間がレビューするため。必要な場合は Issue を作成する
- **WIP コミット禁止**: 動作しないコードはコミットしない
- `docs/dev-charter/` 配下のファイルの直接編集（変更は dev-charter リポジトリ本体に Issue を立て `git subtree pull` で取り込む）
