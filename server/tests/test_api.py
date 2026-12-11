import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("ADMIN_PASSWORD", "test-password")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://example.invalid/v1")
    app = create_app()
    return TestClient(app)


def test_health_and_presets(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["slogan"] == "今天你装了吗"
    software = client.get("/api/software").json()
    slugs = {item["slug"] for item in software}
    expected = {
        "mysql",
        "nodejs",
        "python",
        "jdk",
        "git",
        "maven",
        "redis",
        "docker",
        "nginx",
        "go",
        "rust",
        "mongodb",
        "postgresql",
        "vscode",
        "idea",
        "homebrew",
        "nvm",
    }
    assert expected <= slugs
    assert next(item for item in software if item["slug"] == "vscode")["install_kind"] == "official_link"
    assert next(item for item in software if item["slug"] == "mysql")["install_kind"] == "script"


def test_admin_feedback_and_stats(client):
    assert client.post("/api/admin/login", json={"password": "nope"}).status_code == 401
    token = client.post("/api/admin/login", json={"password": "test-password"}).json()["token"]
    assert client.get("/api/admin/stats").status_code == 401
    headers = {"Authorization": f"Bearer {token}"}
    software = next(item for item in client.get("/api/software").json() if item["slug"] == "git")
    plan_id = db.execute(
        """
        INSERT INTO plans
        (software_id, version, platform, markdown, script, script_shell, model, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            software["id"],
            "2.47.1",
            "windows",
            "## 一键安装脚本\n\n```powershell\nWrite-Output 'hi'\n```\n",
            "Write-Output 'hi'",
            "powershell",
            "test",
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
        ),
    )
    feedback = client.post(f"/api/plans/{plan_id}/feedback", json={"rating": "invalid", "comment": "端口被占了"})
    assert feedback.status_code == 200
    listing = client.get("/api/admin/feedback?status=pending", headers=headers)
    assert listing.status_code == 200
    item = listing.json()["items"][0]
    assert item["comment"] == "端口被占了"
    assert client.post(f"/api/admin/feedback/{item['id']}/resolve", headers=headers).status_code == 200
    edited = client.put(
        f"/api/admin/plans/{plan_id}",
        headers=headers,
        json={"markdown": "## 改过的安装步骤\n刷新 Path 后再验证。\n"},
    )
    assert edited.status_code == 200
    assert "改过的安装步骤" in edited.json()["markdown"]
    plans = client.get("/api/admin/plans?q=git", headers=headers)
    assert plans.json()["total"] == 1
    stats = client.get("/api/admin/stats", headers=headers).json()
    assert stats["totals"]["plans"] == 1
    assert stats["totals"]["software"] >= 17
    assert client.delete(f"/api/admin/plans/{plan_id}", headers=headers).status_code == 200


def test_unknown_software_is_404(client):
    assert client.get("/api/software/not-a-real-package/versions").status_code == 404
