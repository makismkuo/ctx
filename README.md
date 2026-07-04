# ctx — Cross-session Context for AI Coding Agents

> **Inspired by [Engram](https://github.com/Gentleman-Programming/engram), but Python-native and designed for the Hermes ↔ Codex dual-agent workflow.**

`ctx` is a lightweight, zero-dependency CLI that persists and retrieves context across AI coding sessions. It uses SQLite + FTS5 full-text search to give your agents—and you—a shared memory layer that doesn't evaporate when a session ends.

```bash
# Save what you're working on
ctx save "CRM module uses FastAPI + SQLite backend" --tags "arch,backend"

# Find it later
ctx search "CRM database"
ctx recent --limit 5
ctx stats
```

## Why

Your AI agents (Hermes, Codex, Claude Code, etc.) start each session with a blank slate. Every time you switch platforms (WeChat → terminal → web), context is lost. `ctx` fixes this:

- **Cross-session**: memories persist in `~/.ctx/memories.db`
- **Cross-agent**: Hermes, Codex, or any tool that can run a CLI command
- **Cross-platform**: single-file Python, runs anywhere with Python 3.8+
- **FTS5 search**: full-text search, not just keyword matching

## Quick start

```bash
# No install needed — just run it
python3 ctx.py save "my first memory"

# Or install to PATH (optional)
chmod +x ctx.py && sudo cp ctx.py /usr/local/bin/ctx
ctx save "even easier"
```

## Usage

```text
save <content>    Save a memory
  --tags, -t        Comma-separated tags (e.g. "arch,backend,hermes")
  --source, -s      Source agent name (auto-detected if possible)

search <query>    Full-text search via FTS5
  --limit, -l       Max results (default: 10)

recent            Show recent memories
  --limit, -l       Max results (default: 10)

delete <id>       Delete a memory by ID

stats             Usage statistics (total, by source, by tag)
```

## Examples

```bash
# Tag memories by platform
ctx save "讨论：君诚网站改用 WordPress" --tags "school,website" --source "weixin"
ctx save "部署了 harbor 博客文章到 GitHub Pages" --tags "blog,deploy" --source "terminal"

# Search with FTS5
ctx search "WordPress"            # Basic keyword
ctx search "school OR website"    # Boolean
ctx search '"君诚学校"'           # Exact phrase

# Daily checkpoint
ctx save $(date "+%Y-%m-%d 工作摘要") --tags "daily"
ctx recent --limit 5
```

## How it differs from Engram

| Feature | Engram | ctx |
|---------|--------|-----|
| Language | Go | Python (stdlib only) |
| Dependencies | Brew tap / binary | Zero — just Python 3.8+ |
| Size | ~20MB binary | ~8KB single script |
| MCP support | ✅ Native | ❌ CLI-only (simpler) |
| Agent auto-detect | ❌ | ✅ Detects Hermes/Codex by env |
| Chinese search | ❌ | ✅ FTS5 with Chinese support |
| Focus | Universal MCP memory | Hermes ↔ Codex workflow |

## File structure

```
~/.ctx/memories.db    SQLite database (auto-created)
ctx.py                Single-file CLI (this repo)
```

---

**Seb** — built for the Hermes + Codex workflow.
