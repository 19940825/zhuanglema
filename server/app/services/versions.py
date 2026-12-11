from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree

import httpx

from app import db
from app.config import Settings
from app.errors import AppError
from app.services.http_client import make_client
from app.services.markdown_tools import is_stable_version, version_key

log = logging.getLogger("zhuanglema")

GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "zhuanglema/1.0",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp() -> str:
    return _now().isoformat(timespec="seconds")


def _is_eol(value) -> bool:
    if value in (False, None, "false", ""):
        return False
    if value is True or value == "true":
        return True
    try:
        day = datetime.fromisoformat(str(value)[:10]).date()
    except ValueError:
        return False
    return day < _now().date()


def _dedupe(items: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result = []
    for item in items:
        version = str(item.get("version", "")).strip().lstrip("vV")
        if not version or version in seen or not is_stable_version(version):
            continue
        seen.add(version)
        result.append(
            {
                "version": version,
                "recommended": bool(item.get("recommended")),
                "label": item.get("label") or "",
            }
        )
    return result


def _finish(items: list[dict], limit: int = 6) -> list[dict]:
    rows = _dedupe(items)
    rows.sort(key=lambda item: (item["recommended"], version_key(item["version"])), reverse=True)
    chosen = rows[:limit]
    if chosen and not any(item["recommended"] for item in chosen):
        chosen[0]["recommended"] = True
    for item in chosen:
        if item["recommended"] and not item["label"]:
            item["label"] = "最新稳定版"
        elif not item["label"]:
            item["label"] = "稳定版"
    chosen.sort(key=lambda item: item["recommended"], reverse=True)
    return chosen


async def _github_versions(client: httpx.AsyncClient, repo: str) -> list[dict]:
    response = await client.get(
        f"https://api.github.com/repos/{repo}/releases",
        params={"per_page": 100},
        headers=GITHUB_HEADERS,
    )
    response.raise_for_status()
    items = []
    for release in response.json():
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name") or "").lstrip("vV")
        if is_stable_version(tag):
            items.append({"version": tag})
    return _finish(items)


async def fetch_nodejs(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get("https://nodejs.org/dist/index.json")
    response.raise_for_status()
    by_major: dict[int, dict] = {}
    for item in response.json():
        version = str(item.get("version", "")).lstrip("v")
        if not is_stable_version(version):
            continue
        major = int(version.split(".")[0])
        if major not in by_major:
            by_major[major] = {"version": version, "lts": bool(item.get("lts"))}
    if not by_major:
        return []
    majors = sorted(by_major, reverse=True)[:5]
    lts_majors = [major for major in majors if by_major[major]["lts"]]
    recommended_major = lts_majors[0] if lts_majors else majors[0]
    rows = []
    for major in majors:
        info = by_major[major]
        rows.append(
            {
                "version": info["version"],
                "recommended": major == recommended_major,
                "label": "最新稳定版" if major == recommended_major else ("LTS" if info["lts"] else "当前版"),
            }
        )
    return _finish(rows)


async def fetch_endoflife(client: httpx.AsyncClient, product: str) -> list[dict]:
    slugs = [product]
    if product == "docker":
        slugs = ["docker", "docker-engine"]
    payload = None
    last_error: Exception | None = None
    for slug in slugs:
        response = await client.get(f"https://endoflife.date/api/{slug}.json")
        if response.status_code == 404:
            last_error = AppError(404, f"endoflife 没有 {slug}")
            continue
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            last_error = exc
            continue
        payload = response.json()
        break
    if payload is None:
        raise last_error or AppError(502, "版本源没有返回数据")
    supported = []
    ended = []
    for item in payload:
        latest = str(item.get("latest") or "").strip()
        if not is_stable_version(latest):
            continue
        row = {
            "version": latest,
            "lts": bool(item.get("lts")),
            "eol": _is_eol(item.get("eol")),
        }
        (ended if row["eol"] else supported).append(row)
    supported_versions = {row["version"] for row in supported}
    pool = supported + [row for row in ended if row["version"] not in supported_versions]
    if not pool:
        return []
    basis = supported or pool
    lts_rows = [row for row in basis if row["lts"]]
    recommended = max(lts_rows or basis, key=lambda row: version_key(row["version"]))
    rows = []
    for row in pool:
        label = "最新稳定版" if row["version"] == recommended["version"] else ("LTS" if row["lts"] else "稳定版")
        rows.append(
            {
                "version": row["version"],
                "recommended": row["version"] == recommended["version"],
                "label": label,
            }
        )
    return _finish(rows, limit=6)


async def fetch_go(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get("https://go.dev/dl/?mode=json&include=all")
    response.raise_for_status()
    by_minor: dict[str, str] = {}
    for item in response.json():
        if not item.get("stable"):
            continue
        version = str(item.get("version", "")).removeprefix("go")
        if not is_stable_version(version):
            continue
        parts = version.split(".")
        minor = ".".join(parts[:2]) if len(parts) >= 2 else version
        if minor not in by_minor or version_key(version) > version_key(by_minor[minor]):
            by_minor[minor] = version
    ordered = sorted(by_minor.values(), key=version_key, reverse=True)[:5]
    return _finish([{"version": version, "recommended": index == 0} for index, version in enumerate(ordered)])


async def fetch_maven(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get(
        "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/maven-metadata.xml"
    )
    response.raise_for_status()
    root = ElementTree.fromstring(response.text)
    versions = []
    for node in root.findall(".//version"):
        text = (node.text or "").strip()
        if is_stable_version(text):
            versions.append(text)
    by_minor: dict[str, str] = {}
    for version in versions:
        parts = version.split(".")
        minor = ".".join(parts[:2]) if len(parts) >= 2 else version
        if minor not in by_minor or version_key(version) > version_key(by_minor[minor]):
            by_minor[minor] = version
    ordered = sorted(by_minor.values(), key=version_key, reverse=True)[:6]
    return _finish([{"version": version, "recommended": index == 0} for index, version in enumerate(ordered)])


async def fetch_adoptium(client: httpx.AsyncClient) -> list[dict]:
    info = (await client.get("https://api.adoptium.net/v3/info/available_releases")).json()
    lts = info.get("most_recent_lts")
    feature = info.get("most_recent_feature_release")
    majors: list[int] = []
    for major in (lts, 21, 17, feature):
        if isinstance(major, int) and major not in majors:
            majors.append(major)
    rows = []
    for major in majors[:4]:
        response = await client.get(
            f"https://api.adoptium.net/v3/assets/latest/{major}/hotspot",
            params={"architecture": "x64", "image_type": "jdk", "os": "windows", "vendor": "eclipse"},
        )
        if response.status_code != 200:
            continue
        data = response.json()
        if not data:
            continue
        release_name = str(data[0].get("release_name") or "")
        version = release_name.removeprefix("jdk-")
        if not is_stable_version(version):
            continue
        if major == lts:
            label = "最新稳定版"
        elif major == feature:
            label = "最新特性版"
        else:
            label = "LTS"
        rows.append({"version": version, "recommended": major == lts, "label": label})
    return _finish(rows, limit=4)


async def fetch_vscode(client: httpx.AsyncClient) -> list[dict]:
    response = await client.get("https://update.code.visualstudio.com/api/releases/stable")
    response.raise_for_status()
    rows = []
    for index, version in enumerate(response.json()):
        if not is_stable_version(str(version)):
            continue
        rows.append({"version": str(version), "recommended": index == 0, "label": "最新稳定版" if index == 0 else "稳定版"})
        if len(rows) >= 6:
            break
    return _finish(rows)


async def fetch_jetbrains(client: httpx.AsyncClient, code: str) -> list[dict]:
    response = await client.get(
        "https://data.services.jetbrains.com/products/releases",
        params={"code": code or "IIC", "type": "release"},
    )
    response.raise_for_status()
    releases = response.json().get(code or "IIC") or []
    by_minor: dict[str, str] = {}
    for item in releases:
        version = str(item.get("version") or "")
        parts = version.split(".")
        if not parts or not all(part.isdigit() for part in parts):
            continue
        if not 2 <= len(parts) <= 3:
            continue
        if not is_stable_version(version):
            continue
        minor = ".".join(parts[:2])
        if minor not in by_minor or version_key(version) > version_key(by_minor[minor]):
            by_minor[minor] = version
    ordered = sorted(by_minor.values(), key=version_key, reverse=True)[:6]
    return _finish([{"version": version, "recommended": index == 0} for index, version in enumerate(ordered)])


async def fetch_npm(client: httpx.AsyncClient, package: str) -> list[dict]:
    response = await client.get(
        f"https://registry.npmjs.org/{package}",
        headers={"Accept": "application/vnd.npm.install-v1+json"},
    )
    response.raise_for_status()
    data = response.json()
    latest = str((data.get("dist-tags") or {}).get("latest") or "")
    versions = [version for version in (data.get("versions") or {}) if is_stable_version(version)]
    by_major: dict[str, str] = {}
    for version in versions:
        major = version.split(".")[0]
        if major not in by_major or version_key(version) > version_key(by_major[major]):
            by_major[major] = version
    ordered = sorted(by_major.values(), key=version_key, reverse=True)[:6]
    return _finish(
        [
            {"version": version, "recommended": version == latest or (not latest and index == 0)}
            for index, version in enumerate(ordered)
        ]
    )


async def fetch_pypi(client: httpx.AsyncClient, package: str) -> list[dict]:
    response = await client.get(f"https://pypi.org/pypi/{package}/json")
    response.raise_for_status()
    data = response.json()
    latest = str((data.get("info") or {}).get("version") or "")
    releases = [version for version in (data.get("releases") or {}) if is_stable_version(version)]
    by_minor: dict[str, str] = {}
    for version in releases:
        parts = version.split(".")
        minor = ".".join(parts[:2]) if len(parts) >= 2 else version
        if minor not in by_minor or version_key(version) > version_key(by_minor[minor]):
            by_minor[minor] = version
    ordered = sorted(by_minor.values(), key=version_key, reverse=True)[:6]
    return _finish(
        [{"version": version, "recommended": version == latest or index == 0} for index, version in enumerate(ordered)]
    )


async def fetch_maven_coords(client: httpx.AsyncClient, coords: str) -> list[dict]:
    group, artifact = (coords.split(":", 1) + [""])[:2]
    if not group or not artifact:
        raise AppError(400, "Maven 坐标需要 group:artifact")
    path = group.replace(".", "/")
    response = await client.get(f"https://repo1.maven.org/maven2/{path}/{artifact}/maven-metadata.xml")
    response.raise_for_status()
    root = ElementTree.fromstring(response.text)
    versions = [node.text.strip() for node in root.findall(".//version") if node.text and is_stable_version(node.text.strip())]
    ordered = sorted(versions, key=version_key, reverse=True)[:6]
    return _finish([{"version": version, "recommended": index == 0} for index, version in enumerate(ordered)])


async def fetch_versions_live(software: dict, platform: str) -> tuple[list[dict], str]:
    source = software["version_source"]
    ref = software.get("source_ref") or ""
    async with make_client(read=40) as client:
        if source == "nodejs_dist":
            return await fetch_nodejs(client), "nodejs_dist"
        if source == "endoflife":
            return await fetch_endoflife(client, ref or software["slug"]), "endoflife"
        if source == "go_dl":
            return await fetch_go(client), "go_dl"
        if source == "maven":
            return await fetch_maven(client), "maven"
        if source == "adoptium":
            return await fetch_adoptium(client), "adoptium"
        if source == "vscode":
            return await fetch_vscode(client), "vscode"
        if source == "jetbrains":
            return await fetch_jetbrains(client, ref or "IIC"), "jetbrains"
        if source == "github":
            return await _github_versions(client, ref), "github"
        if source == "npm":
            return await fetch_npm(client, ref), "npm"
        if source == "pypi":
            return await fetch_pypi(client, ref), "pypi"
        if source == "nvm":
            repo = "coreybutler/nvm-windows" if platform == "windows" else "nvm-sh/nvm"
            return await _github_versions(client, repo), "github"
        raise AppError(400, f"不认识的版本源 {source}")


def read_cache(software_id: int, platform: str, ttl_hours: int) -> dict | None:
    row = db.query_one(
        "SELECT payload, source, fetched_at FROM version_cache WHERE software_id = ? AND platform = ?",
        (software_id, platform),
    )
    if not row:
        return None
    fetched = datetime.fromisoformat(row["fetched_at"])
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    if _now() - fetched > timedelta(hours=ttl_hours):
        return None
    return {
        "versions": json.loads(row["payload"]),
        "source": row["source"],
        "fetched_at": row["fetched_at"],
    }


def write_cache(software_id: int, platform: str, versions: list[dict], source: str) -> str:
    fetched = _stamp()
    db.execute(
        """
        INSERT INTO version_cache (software_id, platform, payload, source, fetched_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(software_id, platform) DO UPDATE SET
          payload = excluded.payload,
          source = excluded.source,
          fetched_at = excluded.fetched_at
        """,
        (software_id, platform, json.dumps(versions, ensure_ascii=False), source, fetched),
    )
    return fetched


async def list_versions(settings: Settings, software: dict, platform: str, refresh: bool, ai_fallback) -> dict:
    if not refresh:
        cached = read_cache(software["id"], platform, settings.version_ttl_hours)
        if cached and cached["versions"]:
            return cached
    source = software["version_source"]
    versions: list[dict] = []
    if source != "ai":
        try:
            versions, source = await fetch_versions_live(software, platform)
        except Exception as exc:
            log.warning("版本源失败 %s: %s", software["slug"], exc)
            versions = []
    if not versions:
        versions = await ai_fallback(software, platform)
        source = "ai"
    if not versions:
        raise AppError(502, "没能拿到版本列表，换个说法再试一次")
    fetched = write_cache(software["id"], platform, versions, source)
    return {"versions": versions, "source": source, "fetched_at": fetched}
