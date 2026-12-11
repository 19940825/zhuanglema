from __future__ import annotations

import json
import re
from typing import Any

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)[^\n]*\n(.*?)```", re.S)
PRE_RE = re.compile(r"alpha|beta|rc|preview|snapshot|nightly|milestone|canary|dev", re.I)
VERIFY_RE = re.compile(
    r"(--version|-version|\s-v\b|\s-V\b|Get-Command|where\.exe|command -v|\bwhich\b)",
    re.I,
)
ENV_RE = re.compile(
    r"(PATH|Path|JAVA_HOME|MAVEN_HOME|MYSQL_HOME|NVM_DIR|CARGO_HOME|GOROOT|setx|Environment::|export\s)",
)


def parse_json_loose(text: str) -> Any:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def unwrap_markdown(text: str) -> str:
    raw = text.strip()
    match = re.match(r"^```(?:markdown|md)?\s*\n(.*)\n```\s*$", raw, re.S | re.I)
    if match:
        return match.group(1).strip()
    return raw


def is_stable_version(version: str) -> bool:
    text = version.strip().lstrip("vV")
    if not text or PRE_RE.search(text):
        return False
    return bool(re.match(r"^\d+(\.\d+){0,3}(\+\d+)?$", text))


def version_key(version: str) -> tuple[int, ...]:
    nums = [int(item) for item in re.findall(r"\d+", version)]
    return tuple(nums or [0])


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug[:60]


def contains_alias(query: str, alias: str) -> bool:
    needle = alias.strip().lower()
    if len(needle) < 2:
        return False
    haystack = query.lower()
    if len(needle) <= 3:
        return re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", haystack) is not None
    return needle in haystack


def extract_script(markdown: str, platform: str) -> tuple[str | None, str]:
    blocks = []
    for lang, body in FENCE_RE.findall(markdown):
        text = body.strip()
        if text:
            blocks.append((lang.lower(), text))
    if platform == "windows":
        prefer = {"powershell", "ps1", "pwsh"}
        shell = "powershell"
    else:
        prefer = {"bash", "sh", "shell", "zsh"}
        shell = "bash"
    for lang, body in blocks:
        if lang in prefer:
            return body, shell
    for lang, body in blocks:
        if lang in {"json", "text", "markdown", "md", "xml", "html"}:
            continue
        if platform == "windows" and re.search(r"\$|Write-|msiexec|Get-", body):
            return body, "powershell"
        if platform != "windows" and re.search(r"\b(sudo|brew|apt|export|set -e)\b|#!/", body):
            return body, shell
    return None, "none"


def script_problems(script: str | None, version: str, hosts: list[str]) -> list[str]:
    problems: list[str] = []
    if not script:
        return ["没有可执行的安装脚本代码块"]
    chinese = re.findall(r"[\u4e00-\u9fff]", script)
    if len(chinese) < 8:
        problems.append("脚本里的中文注释太少")
    if not VERIFY_RE.search(script):
        problems.append("缺少安装验证命令")
    if not ENV_RE.search(script):
        problems.append("缺少环境变量配置")
    core = version.split("+")[0]
    if core not in script and version not in script:
        problems.append("脚本没有写上指定版本号")
    if hosts and not any(host and host in script for host in hosts):
        problems.append("脚本没有使用给定的官方下载域名")
    return problems


def strip_code_fences(markdown: str) -> str:
    return re.sub(r"```.*?```", "", markdown, flags=re.S).strip()
