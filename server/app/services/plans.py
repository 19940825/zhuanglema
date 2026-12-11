from __future__ import annotations

import re

from app import db
from app.config import Settings
from app.errors import AppError
from app.seed import software_public, utcnow
from app.services.ai import write_plan
from app.services.assets import build_hints
from app.services.markdown_tools import extract_script, script_problems, strip_code_fences

LEARNING_RE = re.compile(r"教程|课程|书籍|视频课|推荐阅读")


def _get(software_id: int, version: str, platform: str) -> dict | None:
    return db.query_one(
        "SELECT * FROM plans WHERE software_id = ? AND version = ? AND platform = ?",
        (software_id, version, platform),
    )


def bump_selection(software_id: int, version: str, platform: str) -> None:
    now = utcnow()
    db.execute(
        """
        INSERT INTO selection_stats (software_id, version, platform, count, updated_at)
        VALUES (?, ?, ?, 1, ?)
        ON CONFLICT(software_id, version, platform) DO UPDATE SET
          count = count + 1,
          updated_at = excluded.updated_at
        """,
        (software_id, version, platform, now),
    )


def plan_public(plan: dict, software: dict, cached: bool = False, warning: str | None = None) -> dict:
    return {
        "id": plan["id"],
        "software": software_public(software),
        "version": plan["version"],
        "platform": plan["platform"],
        "markdown": plan["markdown"],
        "script": plan["script"],
        "script_shell": plan["script_shell"],
        "model": plan["model"],
        "created_at": plan["created_at"],
        "updated_at": plan["updated_at"],
        "cached": cached,
        "warning": warning,
    }


def _save(software: dict, version: str, platform: str, markdown: str, script: str | None, shell: str, model: str) -> dict:
    now = utcnow()
    db.execute(
        """
        INSERT INTO plans
        (software_id, version, platform, markdown, script, script_shell, model, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(software_id, version, platform) DO UPDATE SET
          markdown = excluded.markdown,
          script = excluded.script,
          script_shell = excluded.script_shell,
          model = excluded.model,
          updated_at = excluded.updated_at
        """,
        (software["id"], version, platform, markdown, script, shell, model, now, now),
    )
    saved = _get(software["id"], version, platform)
    if not saved:
        raise AppError(500, "方案写进数据库时丢了")
    return saved


def _prepare_delivery(software: dict, markdown: str, platform: str) -> tuple[str, str | None, str, list[str]]:
    if software["install_kind"] == "official_link":
        cleaned = strip_code_fences(markdown)
        problems = []
        if "http" not in cleaned:
            problems.append("没有官方下载链接")
        if not re.search(r"安装|下载", cleaned):
            problems.append("没有安装步骤")
        if LEARNING_RE.search(cleaned):
            problems.append("混进了学习资料")
        return cleaned, None, "none", problems
    script, shell = extract_script(markdown, platform)
    problems = script_problems(script, "", [])
    if LEARNING_RE.search(markdown):
        problems.append("混进了学习资料")
    return markdown, script, shell, problems


async def generate_plan(settings: Settings, software: dict, version: str, platform: str, force: bool) -> dict:
    existing = _get(software["id"], version, platform)
    if existing and not force:
        bump_selection(software["id"], version, platform)
        return plan_public(existing, software, cached=True)
    hints = await build_hints(software, version, platform)
    markdown = await write_plan(settings, software, version, platform, hints)
    markdown, script, shell, problems = _prepare_delivery(software, markdown, platform)
    if software["install_kind"] != "official_link":
        problems = script_problems(script, version, hints.get("hosts") or [])
        if LEARNING_RE.search(markdown):
            problems.append("混进了学习资料")
    warning = None
    if problems:
        markdown = await write_plan(settings, software, version, platform, hints, problems)
        markdown, script, shell, problems = _prepare_delivery(software, markdown, platform)
        if software["install_kind"] != "official_link":
            problems = script_problems(script, version, hints.get("hosts") or [])
            if LEARNING_RE.search(markdown):
                problems.append("混进了学习资料")
        if problems:
            warning = "装装觉得这份方案还不够稳：" + "；".join(problems)
    saved = _save(software, version, platform, markdown, script, shell, settings.deepseek_model)
    bump_selection(software["id"], version, platform)
    return plan_public(saved, software, cached=False, warning=warning)


def update_plan_markdown(plan_id: int, markdown: str) -> dict:
    row = db.query_one(
        """
        SELECT p.*, s.install_kind
        FROM plans p JOIN software s ON s.id = p.software_id
        WHERE p.id = ?
        """,
        (plan_id,),
    )
    if not row:
        raise AppError(404, "方案不存在")
    software = db.query_one("SELECT * FROM software WHERE id = ?", (row["software_id"],))
    assert software is not None
    if software["install_kind"] == "official_link":
        script, shell = None, "none"
        markdown = strip_code_fences(markdown)
    else:
        script, shell = extract_script(markdown, row["platform"])
    db.execute(
        "UPDATE plans SET markdown = ?, script = ?, script_shell = ?, updated_at = ? WHERE id = ?",
        (markdown, script, shell, utcnow(), plan_id),
    )
    saved = db.query_one("SELECT * FROM plans WHERE id = ?", (plan_id,))
    assert saved is not None
    return plan_public(saved, software, cached=False)


def delete_plan(plan_id: int) -> None:
    if not db.query_one("SELECT id FROM plans WHERE id = ?", (plan_id,)):
        raise AppError(404, "方案不存在")
    db.execute("DELETE FROM plans WHERE id = ?", (plan_id,))


def add_feedback(plan_id: int, rating: str, comment: str) -> dict:
    if not db.query_one("SELECT id FROM plans WHERE id = ?", (plan_id,)):
        raise AppError(404, "方案不存在")
    now = utcnow()
    feedback_id = db.execute(
        "INSERT INTO feedback (plan_id, rating, comment, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
        (plan_id, rating, comment.strip(), now),
    )
    return {"id": feedback_id, "plan_id": plan_id, "rating": rating, "comment": comment.strip(), "status": "pending", "created_at": now}
