---
description: python-spotify-tools の開発で AI が従う規則: ブランチ運用と開発フロー、タスク別の手順（バグ修正・機能実装・テスト作成）、作業前の確認事項、設計・コーディング規則、Git 運用、エラー対応、ローカルコマンドと CI の順序、pre-commit フックとコードレビュー要件。
read_when: コード変更・バグ修正・テスト作成・レビューの前、または make コマンド・CI・pre-commit の構成を確認するとき。
---

# Development Rules

## Branch
- main
- develop
- feature/*

## Flow
1. Issue
2. feature branch
3. AI implementation
4. PR
5. Review

## Task Procedures

### Fix Bug
1. 再現確認
2. 原因特定
3. 最小修正
4. テスト追加

### Implement Feature
1. `docs/architecture.md` で設計を確認する
2. 最小変更で実装する
3. テストを追加する

### Write Test
1. テスト対象の仕様を確認する
2. 正常系・異常系・境界値を洗い出す
3. fixture は `tests/conftest.py` に定義する
4. モックは Protocol ベースで注入する
5. テスト名は `test_<対象>_<条件>_<期待結果>` の形式にする

## Pre-Coding Checklist

不明・未定の項目があれば**作業前に1回でまとめて**質問する。推測で進めない。

**確認必須:**
- ゴール（完了条件）
- 言語・FW・バージョン制約
- 新規 or 既存コード修正
- テストの要否
- 影響範囲

**確認不要（既存コードに合わせて進める）:**
- コードスタイル / ファイル配置 / 軽微な実装詳細

## Development Philosophy (`docs/dev-charter/topics/SOFTWARE_DESIGN_PRINCIPLES.md`)

- まず小さなツールを構築する（段階的に拡張する）
- ローカルファーストのデザインを優先する（外部サービス依存を避ける）
- インフラストラクチャを最小限に保つ
- **最小限の依存関係**: 新規依存追加前に既存の依存で解決できないか必ず検討する
- オフライン機能を優先する（外部サービスなしで動作することを基本とする）

## Code Design Principles (`docs/dev-charter/PRINCIPLES.md`)

- **変更範囲は必要最小限**（Over-engineering しない）
- **YAGNI**: 今必要ない機能は実装しない
- **DRY の判断**: 2回の重複では抽象化しない、3回目で検討
- **既存コードの再利用**: 新規実装前に類似機能がないか確認
- **TODO/FIXME を残さない**: 実装するか、issue として記録する
- **既存コードのパターンに従う**: 命名規則・アーキテクチャ・ディレクトリ構造

## Coding Rules

- 可読性優先
- 関数は **50行以内**
- 単一責務
- コメントは「なぜそうするか」のみ。コードから自明な処理には書かない

## Git Workflow

- **Conventional Commits** 形式（`feat` / `fix` / `refactor` / `docs` / `chore`）
- **WIP 禁止**: 動作しないコードはコミットしない
- コミット粒度: 機能単位・動作確認 OK 後

## Error & Debug Handling

- エラー発生時は **原因分析 → 修正方針説明 → 実装** の順で進める
- エラーログ・スタックトレースは必ず**全文確認**してから対応（推測で修正しない）
- デバッグ用の `print` 文は本番コードに残さない

## CI / Local Development Commands

```sh
make install        # uv sync
make lint           # ruff check .
make type           # mypy src
make test           # pytest
make all            # lint + type + test
make update-charter # git subtree pull で dev-charter を最新化
```

CI（GitHub Actions）は push / PR のたびに `security`（pre-commit） / `lint`（`ruff check` →
`ruff format --check` → `mypy src`） / `test`（`pytest`） → `build` → `gate`（`CI`）を実行。
docs-only の変更では `lint`/`test`/`build` は自動スキップされる（`changes` job が判定）。
`gate` が Branch Protection の必須ステータスチェック。

## Pre-commit Hooks (.pre-commit-config.yaml)

セキュリティ・品質チェックが自動で走る。以下が有効:

| フック | 内容 |
|---|---|
| gitleaks | シークレット検出（`.gitleaks.toml` 設定） |
| detect-private-key | SSH 秘密鍵検出 |
| detect-dotenv | `.env` ファイルのコミットをブロック |
| no-hardcoded-local-paths | ローカル絶対パスのハードコードをブロック |
| check-added-large-files | 500 KB 超ファイルをブロック |
| trailing-whitespace / end-of-file-fixer | 空白・改行の正規化 |
| check-yaml / check-json / check-merge-conflict | 構文・競合チェック |
| check-local-charter-version | ローカルの `../dev-charter` チェックアウトとの `VERSION` 差分をチェック（sibling が新しい場合はブロック、古い場合は警告） |
| check-markdown-heading-language | Markdown の H2〜H6 見出しに日本語が使われていないか検証 |
| shellcheck | シェルスクリプト静的解析 |

**セキュリティの二層構造:**
- **層1**: 個人のグローバル git フック（`~/.config/git/hooks/pre-commit`）— 開発者個人の全リポジトリに適用される安全網
- **層2**: per-repo の `.pre-commit-config.yaml` — チームとしての強制手段。CI でも必ず動作させる

セットアップ:

```sh
cp docs/dev-charter/.pre-commit-config.yaml .
cp docs/dev-charter/.gitleaks.toml .
