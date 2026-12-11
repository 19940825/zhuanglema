"""真实调用 DeepSeek：认软件、选版本、生成方案、管理员能看见。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method: str, path: str, body: dict | None = None, token: str | None = None, timeout: int = 180):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"{method} {path} -> {exc.code} {detail}") from exc


def chinese_count(text: str) -> int:
    return sum(1 for char in text if "\u4e00" <= char <= "\u9fff")


def main() -> None:
    health = call("GET", "/api/health")
    if health.get("slogan") != "今天你装了吗":
        raise SystemExit(f"健康检查不对: {health}")

    interpreted = call("POST", "/api/interpret", {"query": "我想装 Git"})
    slug = interpreted["software"]["slug"]
    if slug != "git":
        raise SystemExit(f"没认出 Git: {interpreted}")
    print("interpret", slug, interpreted.get("via"))

    versions = call("GET", "/api/software/git/versions?platform=windows")
    chosen = next((item for item in versions["versions"] if item.get("recommended")), None)
    if not chosen:
        raise SystemExit(f"没有推荐版本: {versions}")
    print("git version", chosen["version"], "source", versions.get("source"))

    plan = call(
        "POST",
        "/api/plans/generate",
        {"slug": "git", "version": chosen["version"], "platform": "windows"},
        timeout=240,
    )
    print("git plan", plan["id"], "cached", plan["cached"], "shell", plan["script_shell"], "warning", plan.get("warning"))
    script = plan.get("script") or ""
    if not script:
        raise SystemExit("Git 方案没有脚本\n" + plan["markdown"][:800])
    if chinese_count(script) < 8:
        raise SystemExit("Git 脚本中文注释太少\n" + script[:800])
    if chosen["version"] not in script and chosen["version"].split("+")[0] not in script:
        raise SystemExit("Git 脚本没有版本号\n" + script[:800])
    if "```" not in plan["markdown"]:
        raise SystemExit("Git Markdown 没有代码块")
    print(plan["markdown"][:700])
    print("---")

    vscode_versions = call("GET", "/api/software/vscode/versions?platform=windows")
    vscode_version = next(item["version"] for item in vscode_versions["versions"] if item.get("recommended"))
    vscode = call(
        "POST",
        "/api/plans/generate",
        {"slug": "vscode", "version": vscode_version, "platform": "windows"},
        timeout=240,
    )
    print("vscode", vscode_version, "script", vscode.get("script"), "warning", vscode.get("warning"))
    if vscode.get("script"):
        raise SystemExit("VS Code 不应该带安装脚本")
    if "http" not in vscode["markdown"]:
        raise SystemExit("VS Code 方案没有官方链接\n" + vscode["markdown"][:800])
    print(vscode["markdown"][:700])

    feedback = call("POST", f"/api/plans/{plan['id']}/feedback", {"rating": "valid", "comment": "端到端看过，脚本里有验证命令"})
    if feedback["status"] != "pending":
        raise SystemExit(feedback)

    token = call("POST", "/api/admin/login", {"password": "zhuanglema"})["token"]
    plans = call("GET", "/api/admin/plans?q=git", token=token)
    stats = call("GET", "/api/admin/stats", token=token)
    if plans["total"] < 1 or stats["totals"]["selections"] < 1:
        raise SystemExit(f"后台没记上: {plans['total']} {stats}")
    print("E2E OK", json.dumps(stats["totals"], ensure_ascii=False))


if __name__ == "__main__":
    main()
