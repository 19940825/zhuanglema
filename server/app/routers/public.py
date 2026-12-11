from __future__ import annotations

from fastapi import APIRouter, Query, Request

from app.errors import AppError
from app.schemas import FeedbackIn, GenerateIn, InterpretIn
from app.services import catalog
from app.services.ai import ai_versions
from app import db
from app.seed import software_public
from app.services.plans import add_feedback, generate_plan, plan_public
from app.services.versions import list_versions

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True, "name": "装了吗", "slogan": "今天你装了吗"}


@router.get("/software")
def software_list():
    return catalog.list_software()


@router.post("/interpret")
async def interpret(body: InterpretIn, request: Request):
    return await catalog.interpret(request.app.state.settings, body.query)


@router.get("/software/{slug}/versions")
async def versions(slug: str, request: Request, platform: str = Query(default="windows"), refresh: bool = False):
    if platform not in {"windows", "macos", "linux"}:
        raise AppError(400, "平台只接受 windows、macos、linux")
    software = catalog.get_software(slug)

    async def fallback(item, plat):
        return await ai_versions(request.app.state.settings, item, plat)

    payload = await list_versions(request.app.state.settings, software, platform, refresh, fallback)
    return {"software": software_public(software), "platform": platform, **payload}


@router.post("/plans/generate")
async def generate(body: GenerateIn, request: Request):
    software = catalog.get_software(body.slug)
    return await generate_plan(request.app.state.settings, software, body.version.strip(), body.platform, body.force)


@router.get("/plans/{plan_id}")
def get_plan(plan_id: int):
    row = db.query_one("SELECT * FROM plans WHERE id = ?", (plan_id,))
    if not row:
        raise AppError(404, "方案不存在")
    software_row = db.query_one("SELECT * FROM software WHERE id = ?", (row["software_id"],))
    if not software_row:
        raise AppError(404, "软件不存在")
    return plan_public(row, software_row)


@router.post("/plans/{plan_id}/feedback")
def feedback(plan_id: int, body: FeedbackIn):
    return add_feedback(plan_id, body.rating, body.comment)
