from __future__ import annotations

from fastapi import APIRouter, Query, Request

from app import db
from app.errors import AppError
from app.schemas import LoginIn, PlanUpdate
from app.services.auth import login, require_token
from app.services.plans import delete_plan, generate_plan, plan_public, update_plan_markdown

router = APIRouter(prefix="/api/admin")


def _guard(request: Request) -> None:
    require_token(request.headers.get("authorization"))


@router.post("/login")
def admin_login(body: LoginIn, request: Request):
    settings = request.app.state.settings
    ip = request.client.host if request.client else "unknown"
    return login(body.password, settings.admin_password, ip)


@router.get("/plans")
def admin_plans(
    request: Request,
    q: str = "",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    _guard(request)
    keyword = f"%{q.strip()}%"
    where = ""
    params: tuple = ()
    if q.strip():
        where = "WHERE s.name LIKE ? OR s.slug LIKE ? OR p.version LIKE ? OR p.platform LIKE ?"
        params = (keyword, keyword, keyword, keyword)
    total = db.query_one(f"SELECT COUNT(*) AS count FROM plans p JOIN software s ON s.id = p.software_id {where}", params)
    rows = db.query(
        f"""
        SELECT p.*, s.name AS software_name, s.slug, s.install_kind
        FROM plans p JOIN software s ON s.id = p.software_id
        {where}
        ORDER BY p.updated_at DESC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    )
    items = []
    for row in rows:
        items.append(
            {
                "id": row["id"],
                "software_name": row["software_name"],
                "slug": row["slug"],
                "install_kind": row["install_kind"],
                "version": row["version"],
                "platform": row["platform"],
                "script_shell": row["script_shell"],
                "model": row["model"],
                "updated_at": row["updated_at"],
                "markdown": row["markdown"],
            }
        )
    return {"total": total["count"] if total else 0, "items": items}


@router.get("/plans/{plan_id}")
def admin_plan_detail(plan_id: int, request: Request):
    _guard(request)
    row = db.query_one("SELECT * FROM plans WHERE id = ?", (plan_id,))
    if not row:
        raise AppError(404, "方案不存在")
    software = db.query_one("SELECT * FROM software WHERE id = ?", (row["software_id"],))
    if not software:
        raise AppError(404, "软件不存在")
    return plan_public(row, software)


@router.put("/plans/{plan_id}")
def admin_update_plan(plan_id: int, body: PlanUpdate, request: Request):
    _guard(request)
    return update_plan_markdown(plan_id, body.markdown)


@router.delete("/plans/{plan_id}")
def admin_delete_plan(plan_id: int, request: Request):
    _guard(request)
    delete_plan(plan_id)
    return {"ok": True}


@router.post("/plans/{plan_id}/regenerate")
async def admin_regenerate(plan_id: int, request: Request):
    _guard(request)
    row = db.query_one("SELECT * FROM plans WHERE id = ?", (plan_id,))
    if not row:
        raise AppError(404, "方案不存在")
    software = db.query_one("SELECT * FROM software WHERE id = ?", (row["software_id"],))
    if not software:
        raise AppError(404, "软件不存在")
    return await generate_plan(request.app.state.settings, software, row["version"], row["platform"], True)


@router.get("/feedback")
def admin_feedback(request: Request, status: str = ""):
    _guard(request)
    where = ""
    params: tuple = ()
    if status in {"pending", "resolved"}:
        where = "WHERE f.status = ?"
        params = (status,)
    rows = db.query(
        f"""
        SELECT f.*, s.name AS software_name, s.slug, p.version, p.platform
        FROM feedback f
        JOIN plans p ON p.id = f.plan_id
        JOIN software s ON s.id = p.software_id
        {where}
        ORDER BY f.created_at DESC
        LIMIT 200
        """,
        params,
    )
    return {"items": rows}


@router.post("/feedback/{feedback_id}/resolve")
def admin_resolve(feedback_id: int, request: Request):
    _guard(request)
    row = db.query_one("SELECT id FROM feedback WHERE id = ?", (feedback_id,))
    if not row:
        raise AppError(404, "反馈不存在")
    db.execute("UPDATE feedback SET status = 'resolved' WHERE id = ?", (feedback_id,))
    return {"ok": True, "id": feedback_id, "status": "resolved"}


@router.get("/stats")
def admin_stats(request: Request):
    _guard(request)
    software_count = db.query_one("SELECT COUNT(*) AS count FROM software")
    plan_count = db.query_one("SELECT COUNT(*) AS count FROM plans")
    pending = db.query_one("SELECT COUNT(*) AS count FROM feedback WHERE status = 'pending'")
    selections = db.query_one("SELECT COALESCE(SUM(count), 0) AS count FROM selection_stats")
    by_software = db.query(
        """
        SELECT s.slug, s.name, COALESCE(SUM(st.count), 0) AS count
        FROM software s
        LEFT JOIN selection_stats st ON st.software_id = s.id
        GROUP BY s.id
        HAVING count > 0
        ORDER BY count DESC, s.sort_order ASC
        LIMIT 20
        """
    )
    by_choice = db.query(
        """
        SELECT s.slug, s.name, st.version, st.platform, st.count
        FROM selection_stats st
        JOIN software s ON s.id = st.software_id
        ORDER BY st.count DESC, st.updated_at DESC
        LIMIT 50
        """
    )
    return {
        "totals": {
            "software": software_count["count"] if software_count else 0,
            "plans": plan_count["count"] if plan_count else 0,
            "feedback_pending": pending["count"] if pending else 0,
            "selections": selections["count"] if selections else 0,
        },
        "by_software": by_software,
        "by_choice": by_choice,
    }


@router.get("/software")
def admin_software(request: Request):
    _guard(request)
    return db.query("SELECT id, slug, name, category, install_kind, version_source, preset, sort_order FROM software ORDER BY sort_order ASC")
