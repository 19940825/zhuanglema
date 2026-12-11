from app.services.markdown_tools import (
    extract_script,
    is_stable_version,
    parse_json_loose,
    script_problems,
    slugify,
)


def test_parse_json_fenced():
    data = parse_json_loose('```json\n{"install": true, "slug": "mysql"}\n```')
    assert data["slug"] == "mysql"


def test_stable_versions():
    assert is_stable_version("26.14.0")
    assert is_stable_version("21.0.6+7")
    assert not is_stable_version("4.0.0-rc-4")
    assert not is_stable_version("1.0.0-alpha.1")


def test_extract_powershell():
    markdown = """## 一键安装脚本

```powershell
# 中文注释：刷新 Path
$env:Path = [Environment]::GetEnvironmentVariable('Path','User')
node -v
```
"""
    script, shell = extract_script(markdown, "windows")
    assert shell == "powershell"
    assert "node -v" in script


def test_script_problems_flags_missing_pieces():
    problems = script_problems("echo hi", "1.2.3", ["nodejs.org"])
    assert problems


def test_slugify():
    assert slugify("IntelliJ IDEA") == "intellij-idea"
