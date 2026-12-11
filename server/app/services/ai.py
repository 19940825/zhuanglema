from __future__ import annotations

import logging

import httpx

from app.config import Settings
from app.errors import AppError
from app.services.markdown_tools import is_stable_version, parse_json_loose, slugify, unwrap_markdown, version_key

log = logging.getLogger("zhuanglema")

ALLOWED_SOURCES = {
    "nodejs_dist",
    "endoflife",
    "go_dl",
    "maven",
    "adoptium",
    "vscode",
    "jetbrains",
    "github",
    "npm",
    "pypi",
    "nvm",
    "ai",
}


async def chat(
    settings: Settings,
    messages: list[dict],
    *,
    temperature: float = 0.2,
    max_tokens: int = 4096,
    json_mode: bool = False,
) -> str:
    if not settings.deepseek_api_key:
        raise AppError(500, "服务端还没配置 DEEPSEEK_API_KEY")
    payload = {
        "model": settings.deepseek_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    url = f"{settings.deepseek_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(20.0, read=180.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code >= 400 and json_mode:
                payload.pop("response_format", None)
                response = await client.post(url, headers=headers, json=payload)
            if response.status_code >= 400:
                detail = response.text[:300].replace(settings.deepseek_api_key, "***")
                raise AppError(502, f"AI 接口返回 {response.status_code}：{detail}")
            data = response.json()
            return str(data["choices"][0]["message"]["content"] or "")
    except AppError:
        raise
    except httpx.HTTPError as exc:
        log.warning("AI 请求失败: %s", exc)
        raise AppError(502, "AI 服务暂时连不上，过一会儿再试") from exc


def _catalog_brief(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        lines.append(f"- slug={row['slug']} name={row['name']} kind={row['install_kind']}")
    return "\n".join(lines)


async def interpret_query(settings: Settings, query: str, catalog: list[dict]) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                "你只做一件事：从用户的话里识别要安装的软件。"
                "只返回 JSON，不要解释。"
                "如果用户不是在要安装软件，返回 {\"install\": false}。"
                "如果是，返回 {\"install\": true, \"slug\": \"英文短横线\", \"name\": \"展示名\", "
                "\"install_kind\": \"script 或 official_link\", \"version_source\": \"来源\", \"source_ref\": \"参数\"}。"
                "version_source 只能是 nodejs_dist、endoflife、go_dl、maven、adoptium、vscode、jetbrains、github、npm、pypi、nvm、ai。"
                "已有目录里的软件必须用目录中的 slug。GUI 安装器（编辑器、IDE）用 official_link，其余用 script。"
                "github 的 source_ref 写成 owner/repo，npm/pypi 写成包名，maven 写成 group:artifact，endoflife 写成产品 slug。"
            ),
        },
        {
            "role": "user",
            "content": f"已有软件目录：\n{_catalog_brief(catalog)}\n\n用户说：{query}\n只返回 JSON。",
        },
    ]
    raw = await chat(settings, messages, temperature=0, max_tokens=400, json_mode=True)
    try:
        data = parse_json_loose(raw)
    except Exception as exc:
        raise AppError(502, "AI 没把软件名说清楚") from exc
    if not isinstance(data, dict) or not data.get("install"):
        raise AppError(400, "这句话里没听出来要装什么，直接写软件名试试")
    slug = slugify(str(data.get("slug") or data.get("name") or ""))
    name = str(data.get("name") or "").strip()
    if not name:
        raise AppError(400, "没有识别出软件名")
    source = str(data.get("version_source") or "ai")
    if source not in ALLOWED_SOURCES:
        source = "ai"
    kind = str(data.get("install_kind") or "script")
    if kind not in {"script", "official_link"}:
        kind = "script"
    return {
        "slug": slug or slugify(name) or "custom-app",
        "name": name[:40],
        "install_kind": kind,
        "version_source": source,
        "source_ref": str(data.get("source_ref") or "")[:120],
    }


async def ai_versions(settings: Settings, software: dict, platform: str) -> list[dict]:
    messages = [
        {
            "role": "system",
            "content": (
                "列出该软件当前仍适合安装的稳定版本，最多 6 个。"
                "不要预发布。把最新稳定版标 recommended=true，并只标一个。"
                "只返回 JSON：{\"versions\": [{\"version\": \"x.y.z\", \"recommended\": true, \"label\": \"最新稳定版\"}]}。"
            ),
        },
        {
            "role": "user",
            "content": f"软件：{software['name']}。平台：{platform}。只返回 JSON。",
        },
    ]
    raw = await chat(settings, messages, temperature=0.1, max_tokens=600, json_mode=True)
    try:
        data = parse_json_loose(raw)
    except Exception as exc:
        raise AppError(502, "AI 没有给出版本列表") from exc
    rows = data.get("versions") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    cleaned = []
    for item in rows:
        if isinstance(item, str):
            version = item
            recommended = False
            label = ""
        elif isinstance(item, dict):
            version = str(item.get("version") or "")
            recommended = bool(item.get("recommended"))
            label = str(item.get("label") or "")
        else:
            continue
        version = version.strip().lstrip("vV")
        if is_stable_version(version):
            cleaned.append({"version": version, "recommended": recommended, "label": label})
    cleaned.sort(key=lambda item: version_key(item["version"]), reverse=True)
    if cleaned and not any(item["recommended"] for item in cleaned):
        cleaned[0]["recommended"] = True
        cleaned[0]["label"] = cleaned[0]["label"] or "最新稳定版"
    return cleaned[:6]


def _plan_system() -> str:
    return (
        "你是安装脚本工程师，只写安装本身。"
        "禁止介绍软件是做什么的，禁止推荐教程、课程、书籍、视频、博客或学习路线。"
        "版本必须等于用户指定的版本，不要改成别的版本。"
        "给了官方下载地址就必须使用这些地址，不要编造 URL。"
        "没有把握的下载地址宁可不写，也不要写一个会 404 的链接；脚本遇到下载失败要立刻退出并打印状态码。"
        "Windows 只写 PowerShell。macOS 和 Linux 只写 Bash。"
        "脚本要求："
        "1. 用中文注释说明每一步。"
        "2. 配置环境变量，并刷新当前会话里的 PATH。"
        "3. 结尾有验证命令，验证失败则非零退出。"
        "4. 处理常见问题：已安装同版本则跳过、权限不够要说明、PATH 没刷新、端口占用、下载失败。"
        "5. 不要在安装 A 的脚本里顺带安装别的大型软件；缺依赖时打印需要先装什么并退出。"
        "不要用一个代码块包裹整篇 Markdown。不要在正文前后加解释。"
    )


def _plan_user(software: dict, version: str, platform: str, hints: dict, problems: list[str] | None) -> str:
    urls = "\n".join(f"- {url}" for url in hints.get("urls") or []) or "- 没有预置直链，不确定就不要编造"
    kind = software["install_kind"]
    if kind == "official_link":
        shape = (
            "交付类型是官方安装包。不要输出 PowerShell 或 Bash 脚本，不要使用代码块。"
            "Markdown 结构固定为：\n"
            "## 官方安装包\n给出当前平台的直链，用 Markdown 链接。\n"
            "## 安装步骤\n最多 5 步，只写下载和点击安装。\n"
            "## 装完怎么确认\n一条验证命令，以及期望看到的版本号。\n"
        )
    else:
        lang = "powershell" if platform == "windows" else "bash"
        shape = (
            "交付类型是脚本。Markdown 结构固定为：\n"
            "## 一键安装脚本\n"
            f"一个语言标记为 {lang} 的代码块，代码块里就是完整脚本。\n"
            "## 脚本怎么跑\n"
            "最多 4 行：在本应用点一键安装，或者手动用对应终端执行。\n"
            "## 装完之后\n"
            "重开终端、验证命令的期望输出、一个常见问题怎么处理。不要延伸到学习资料。\n"
        )
    extra = ""
    if problems:
        extra = "上一稿有这些问题，必须改正：\n" + "\n".join(f"- {item}" for item in problems) + "\n"
    return (
        f"软件：{software['name']}\n"
        f"slug：{software['slug']}\n"
        f"版本：{version}\n"
        f"平台：{platform}\n"
        f"官方地址：\n{urls}\n"
        f"补充事实：\n{hints.get('notes') or '无'}\n"
        f"验证命令建议：{hints.get('verify') or '使用该软件自己的 version 参数'}\n"
        f"环境变量建议：{hints.get('env') or '把可执行文件所在目录加入用户 PATH，并刷新当前会话'}\n"
        f"{extra}{shape}"
    )


async def write_plan(
    settings: Settings,
    software: dict,
    version: str,
    platform: str,
    hints: dict,
    problems: list[str] | None = None,
) -> str:
    messages = [
        {"role": "system", "content": _plan_system()},
        {"role": "user", "content": _plan_user(software, version, platform, hints, problems)},
    ]
    raw = await chat(settings, messages, temperature=0.2, max_tokens=4096, json_mode=False)
    return unwrap_markdown(raw)
