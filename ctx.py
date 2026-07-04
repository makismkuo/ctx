#!/usr/bin/env python3
"""
ctx — Lightweight cross-session memory for AI coding agents.

A single-file CLI tool that persists context across Hermes, Codex, and
any other AI-agent sessions using SQLite + FTS5 full-text search.

Inspired by Engram, but Python-native and optimized for the
Hermes ↔ Codex dual-agent workflow.

Usage:
    ctx save "message" --tags "hermes,weixin"   Save a memory
    ctx search "keywords"                         Search memories
    ctx recent [--limit 10]                       Show recent memories
    ctx delete <id>                               Delete a memory
    ctx stats                                     Show memory statistics
"""

import argparse
import os
import sqlite3
import sys
import textwrap
from datetime import datetime, timezone

DB_DIR = os.path.join(os.path.expanduser("~"), ".ctx")
DB_PATH = os.path.join(DB_DIR, "memories.db")


def get_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def ensure_schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            tags TEXT DEFAULT '',
            source TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
            USING fts5(content, tags, content=memories, content_rowid=id);
        CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
            INSERT INTO memories_fts(rowid, content, tags)
            VALUES (new.id, new.content, new.tags);
        END;
        CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
            INSERT INTO memories_fts(memories_fts, rowid, content, tags)
            VALUES ('delete', old.id, old.content, old.tags);
        END;
    """)


def cmd_save(args):
    conn = get_db()
    ensure_schema(conn)
    tags = args.tags or ""
    source = args.source or detect_source()
    cur = conn.execute(
        "INSERT INTO memories (content, tags, source) VALUES (?, ?, ?)",
        (args.content.strip(), tags, source),
    )
    conn.commit()
    print(f"✅ Saved (id: {cur.lastrowid})")
    conn.close()


def cmd_search(args):
    conn = get_db()
    ensure_schema(conn)
    limit = min(args.limit or 10, 50)
    # FTS5 query with fallback to LIKE
    try:
        rows = conn.execute(
            """SELECT m.id, m.content, m.tags, m.source, m.created_at,
                      rank
               FROM memories_fts f
               JOIN memories m ON m.id = f.rowid
               WHERE memories_fts MATCH ?
               ORDER BY rank
               LIMIT ?""",
            (args.query, limit),
        ).fetchall()
    except sqlite3.OperationalError:
        # FTS5 syntax error fallback
        rows = conn.execute(
            """SELECT id, content, tags, source, created_at, 0 as rank
               FROM memories
               WHERE content LIKE ? OR tags LIKE ?
               ORDER BY id DESC
               LIMIT ?""",
            (f"%{args.query}%", f"%{args.query}%", limit),
        ).fetchall()

    if not rows:
        print("No results.")
        conn.close()
        return

    for row in rows:
        print(
            f"\033[90m[{row['id']}]\033[0m "
            f"\033[36m{row['created_at']}\033[0m"
            f"{' | ' + fmt_tags(row['tags']) if row['tags'] else ''}"
        )
        lines = row["content"].strip().split("\n")
        display = "\n".join(lines[:5])
        if len(lines) > 5:
            display += "\n\033[90m... (truncated)\033[0m"
        print(textwrap.indent(display, "  "))
        print()
    conn.close()


def cmd_recent(args):
    conn = get_db()
    ensure_schema(conn)
    limit = min(args.limit or 10, 50)
    rows = conn.execute(
        "SELECT id, content, tags, source, created_at FROM memories ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()

    if not rows:
        print("No memories yet.")
        conn.close()
        return

    for row in rows:
        tag_str = f" [{row['tags']}]" if row['tags'] else ""
        preview = row['content'].strip()[:80].replace("\n", " ")
        if len(row['content'].strip()) > 80:
            preview += "…"
        print(
            f"\033[90m[{row['id']}]\033[0m "
            f"\033[36m{row['created_at']}\033[0m"
            f"{tag_str}"
            f"\n  {preview}"
        )
        print()
    conn.close()


def cmd_delete(args):
    conn = get_db()
    ensure_schema(conn)
    conn.execute("DELETE FROM memories WHERE id = ?", (args.id,))
    conn.commit()
    if conn.total_changes:
        print(f"🗑️  Deleted id {args.id}")
    else:
        print(f"No memory found with id {args.id}")
    conn.close()


def cmd_stats(args):
    conn = get_db()
    ensure_schema(conn)
    total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    by_source = conn.execute(
        "SELECT source, COUNT(*) as cnt FROM memories WHERE source != '' GROUP BY source ORDER BY cnt DESC"
    ).fetchall()
    by_tag = conn.execute(
        "SELECT tags, COUNT(*) as cnt FROM memories WHERE tags != '' GROUP BY tags ORDER BY cnt DESC LIMIT 20"
    ).fetchall()
    latest = conn.execute(
        "SELECT created_at FROM memories ORDER BY id DESC LIMIT 1"
    ).fetchone()

    print(f"📊 ctx memory stats\n")
    print(f"  Total memories:  {total}")
    if latest:
        print(f"  Latest:          {latest['created_at']}")
    print()
    if by_source:
        print("  By source:")
        for row in by_source:
            print(f"    {row['source']:12s}  {row['cnt']}")
        print()
    if by_tag:
        print("  By tag:")
        for row in by_tag[:10]:
            print(f"    [{row['tags']}]  {row['cnt']}")
    conn.close()


def detect_source():
    """Detect which AI agent invoked this command."""
    # Check common environment variables
    if os.environ.get("HERMES_SESSION"):
        return "hermes"
    if os.environ.get("CODECLIMATE"):
        return "codex"
    for env_name in ["TERM_PROGRAM", "TERMINAL_EMULATOR"]:
        val = os.environ.get(env_name, "")
        if "codex" in val.lower():
            return "codex"
        if "hermes" in val.lower():
            return "hermes"
    return ""


def fmt_tags(tags):
    return " ".join(f"[{t.strip()}]" for t in tags.split(",") if t.strip())


def main():
    parser = argparse.ArgumentParser(
        description="ctx — Lightweight cross-session memory for AI agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              ctx save "项目架构用 FastAPI + SQLite" --tags "arch,backend"
              ctx search "database schema"
              ctx recent --limit 5
              ctx stats
        """),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_save = sub.add_parser("save", help="Save a memory")
    p_save.add_argument("content", help="Memory content")
    p_save.add_argument("--tags", "-t", default="", help="Comma-separated tags")
    p_save.add_argument("--source", "-s", default="", help="Source agent name")
    p_save.set_defaults(func=cmd_save)

    p_search = sub.add_parser("search", help="Search memories (FTS5)")
    p_search.add_argument("query", help="Search query")
    p_search.add_argument("--limit", "-l", type=int, default=10, help="Max results")
    p_search.set_defaults(func=cmd_search)

    p_recent = sub.add_parser("recent", help="Show recent memories")
    p_recent.add_argument("--limit", "-l", type=int, default=10, help="Max results")
    p_recent.set_defaults(func=cmd_recent)

    p_delete = sub.add_parser("delete", help="Delete a memory by ID")
    p_delete.add_argument("id", type=int, help="Memory ID to delete")
    p_delete.set_defaults(func=cmd_delete)

    p_stats = sub.add_parser("stats", help="Show memory statistics")
    p_stats.set_defaults(func=cmd_stats)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
