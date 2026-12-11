from __future__ import annotations

import json
from datetime import datetime, timezone

from app import db

PRESETS = [
    {
        "slug": "mysql",
        "name": "MySQL",
        "aliases": ["mysql", "mysql server", "mysqld"],
        "category": "database",
        "version_source": "endoflife",
        "source_ref": "mysql",
        "install_kind": "script",
        "sort_order": 1,
    },
    {
        "slug": "nodejs",
        "name": "Node.js",
        "aliases": ["node", "nodejs", "node.js"],
        "category": "runtime",
        "version_source": "nodejs_dist",
        "source_ref": "https://nodejs.org/dist/index.json",
        "install_kind": "script",
        "sort_order": 2,
    },
    {
        "slug": "python",
        "name": "Python",
        "aliases": ["python", "python3", "py"],
        "category": "runtime",
        "version_source": "endoflife",
        "source_ref": "python",
        "install_kind": "script",
        "sort_order": 3,
    },
    {
        "slug": "jdk",
        "name": "Java (JDK)",
        "aliases": ["java", "jdk", "openjdk", "temurin"],
        "category": "runtime",
        "version_source": "adoptium",
        "source_ref": "eclipse-temurin",
        "install_kind": "script",
        "sort_order": 4,
    },
    {
        "slug": "git",
        "name": "Git",
        "aliases": ["git"],
        "category": "tool",
        "version_source": "endoflife",
        "source_ref": "git",
        "install_kind": "script",
        "sort_order": 5,
    },
    {
        "slug": "maven",
        "name": "Maven",
        "aliases": ["maven", "mvn"],
        "category": "tool",
        "version_source": "maven",
        "source_ref": "org.apache.maven:apache-maven",
        "install_kind": "script",
        "sort_order": 6,
    },
    {
        "slug": "redis",
        "name": "Redis",
        "aliases": ["redis"],
        "category": "database",
        "version_source": "endoflife",
        "source_ref": "redis",
        "install_kind": "script",
        "sort_order": 7,
    },
    {
        "slug": "docker",
        "name": "Docker",
        "aliases": ["docker", "docker desktop"],
        "category": "tool",
        "version_source": "endoflife",
        "source_ref": "docker",
        "install_kind": "script",
        "sort_order": 8,
    },
    {
        "slug": "nginx",
        "name": "Nginx",
        "aliases": ["nginx"],
        "category": "tool",
        "version_source": "endoflife",
        "source_ref": "nginx",
        "install_kind": "script",
        "sort_order": 9,
    },
    {
        "slug": "go",
        "name": "Go",
        "aliases": ["go", "golang"],
        "category": "runtime",
        "version_source": "go_dl",
        "source_ref": "https://go.dev/dl/?mode=json",
        "install_kind": "script",
        "sort_order": 10,
    },
    {
        "slug": "rust",
        "name": "Rust",
        "aliases": ["rust", "rustc", "cargo", "rustup"],
        "category": "runtime",
        "version_source": "endoflife",
        "source_ref": "rust",
        "install_kind": "script",
        "sort_order": 11,
    },
    {
        "slug": "mongodb",
        "name": "MongoDB",
        "aliases": ["mongodb", "mongo"],
        "category": "database",
        "version_source": "endoflife",
        "source_ref": "mongodb",
        "install_kind": "script",
        "sort_order": 12,
    },
    {
        "slug": "postgresql",
        "name": "PostgreSQL",
        "aliases": ["postgresql", "postgres", "pgsql"],
        "category": "database",
        "version_source": "endoflife",
        "source_ref": "postgresql",
        "install_kind": "script",
        "sort_order": 13,
    },
    {
        "slug": "vscode",
        "name": "VS Code",
        "aliases": ["vscode", "vs code", "visual studio code"],
        "category": "editor",
        "version_source": "vscode",
        "source_ref": "https://update.code.visualstudio.com/api/releases/stable",
        "install_kind": "official_link",
        "sort_order": 14,
    },
    {
        "slug": "idea",
        "name": "IDEA",
        "aliases": ["idea", "intellij", "intellij idea"],
        "category": "editor",
        "version_source": "jetbrains",
        "source_ref": "IIC",
        "install_kind": "official_link",
        "sort_order": 15,
    },
    {
        "slug": "homebrew",
        "name": "Homebrew",
        "aliases": ["homebrew", "brew"],
        "category": "tool",
        "version_source": "github",
        "source_ref": "Homebrew/brew",
        "install_kind": "script",
        "sort_order": 16,
    },
    {
        "slug": "nvm",
        "name": "nvm",
        "aliases": ["nvm"],
        "category": "tool",
        "version_source": "nvm",
        "source_ref": "nvm-sh/nvm",
        "install_kind": "script",
        "sort_order": 17,
    },
]


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed_presets() -> None:
    now = utcnow()
    for item in PRESETS:
        aliases = json.dumps(item["aliases"], ensure_ascii=False)
        existing = db.query_one("SELECT id FROM software WHERE slug = ?", (item["slug"],))
        if existing:
            db.execute(
                """
                UPDATE software
                SET name = ?, aliases = ?, category = ?, version_source = ?, source_ref = ?,
                    install_kind = ?, preset = 1, sort_order = ?
                WHERE slug = ?
                """,
                (
                    item["name"],
                    aliases,
                    item["category"],
                    item["version_source"],
                    item["source_ref"],
                    item["install_kind"],
                    item["sort_order"],
                    item["slug"],
                ),
            )
            continue
        db.execute(
            """
            INSERT INTO software
            (slug, name, aliases, category, version_source, source_ref, install_kind, preset, sort_order, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                item["slug"],
                item["name"],
                aliases,
                item["category"],
                item["version_source"],
                item["source_ref"],
                item["install_kind"],
                item["sort_order"],
                now,
            ),
        )


def software_public(row: dict) -> dict:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "category": row["category"],
        "install_kind": row["install_kind"],
        "preset": bool(row["preset"]),
        "sort_order": row["sort_order"],
        "version_source": row["version_source"],
        "source_ref": row["source_ref"],
    }
