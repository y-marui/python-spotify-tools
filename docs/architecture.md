---
description: Placeholder module structure and layer dependency direction (API to Service to Repository to Storage) carried over from the Python template; not yet adapted to python-spotify-tools. Read it before changing module boundaries, and replace it with the real structure.
read_when: implementing a feature, or checking module and layer structure
---

# Architecture

## Module Structure

| モジュール | 役割 |
|---|---|
| `core` | ビジネスロジック |
| `api` | HTTP interface |
| `repository` | データアクセス |

## Layer Architecture

```
API → Service → Repository → Storage
```

逆方向・循環依存は禁止。
