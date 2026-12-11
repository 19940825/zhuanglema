from __future__ import annotations

import json

from app import db
from app.config import Settings
from app.errors import AppError
from app.seed import software_public, utcnow
from app.services.ai import interpret_query
from app.services.markdown_tools import contains_alias, slugify


def list_software() -> list[dict]:
    rows = db.query("SELECT * FROM software ORDER BY preset DESC, sort_order ASC, name ASC")
    return [software_public(row) for row in rows]


def get_software(slug: str) -> dict:
    row = db.query_one("SELECT * FROM software WHERE slug = ?", (slug,))
    if not row:
        raise AppError(404, "货架上没有这个软件")
    return row


def _aliases(row: dict) -> list[str]:
    try:
        data = json.loads(row["aliases"] or "[]")
    except json.JSONDecodeError:
        return []
    return [str(item) for item in data]


def local_match(query: str, rows: list[dict]) -> dict | None:
    best = None
    best_len = 0
    for row in rows:
        names = [row["name"], row["slug"], *_aliases(row)]
        for name in names:
            if contains_alias(query, name) and len(name.strip()) > best_len:
                best = row
                best_len = len(name.strip())
    return best


def _unique_slug(slug: str) -> str:
    base = slug or "custom-app"
    candidate = base
    index = 2
    while db.query_one("SELECT id FROM software WHERE slug = ?", (candidate,)):
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def create_custom(info: dict) -> dict:
    slug = _unique_slug(info["slug"])
    db.execute(
        """
        INSERT INTO software
        (slug, name, aliases, category, version_source, source_ref, install_kind, preset, sort_order, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, 200, ?)
        """,
        (
            slug,
            info["name"],
            json.dumps([info["name"], slug], ensure_ascii=False),
            "tool",
            info["version_source"],
            info["source_ref"],
            info["install_kind"],
            utcnow(),
        ),
    )
    return get_software(slug)


async def interpret(settings: Settings, query: str) -> dict:
    text = query.strip()
    if not text:
        raise AppError(400, "先说要装什么")
    rows = db.query("SELECT * FROM software ORDER BY sort_order ASC")
    info = None
    try:
        info = await interpret_query(settings, text, [software_public(row) for row in rows])
    except AppError as exc:
        matched = local_match(text, rows)
        if matched and exc.status in {400, 502}:
            return {"query": text, "software": software_public(matched), "via": "local"}
        raise
    matched = next((row for row in rows if row["slug"] == info["slug"]), None)
    if not matched:
        matched = local_match(text, rows) or local_match(info["name"], rows)
    if matched:
        return {"query": text, "software": software_public(matched), "via": "catalog"}
    if not info["slug"]:
        info["slug"] = slugify(info["name"]) or "custom-app"
    created = create_custom(info)
    return {"query": text, "software": software_public(created), "via": "created"}
