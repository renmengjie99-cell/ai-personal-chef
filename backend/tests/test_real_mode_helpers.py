from app import config, rate_limit
from app.personal_chief import _image_to_model_url


def test_image_to_model_url_converts_local_upload(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", isolated_config / "uploads")
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (config.UPLOAD_DIR / "a.jpg").write_bytes(b"\xff\xd8\xff\xe0fake-jpeg")

    url = _image_to_model_url("/uploads/a.jpg")
    assert url.startswith("data:image/jpeg;base64,")


def test_image_to_model_url_passthrough_and_missing(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", isolated_config / "uploads")
    assert _image_to_model_url("https://example.com/a.png") == "https://example.com/a.png"
    # 不存在或试图越出 uploads 目录的地址原样返回，不读取任意文件
    assert _image_to_model_url("/uploads/missing.jpg") == "/uploads/missing.jpg"
    (isolated_config / "secret.txt").write_text("secret", encoding="utf-8")
    assert _image_to_model_url("/uploads/../secret.txt") == "/uploads/../secret.txt"


def test_chat_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 1)
    monkeypatch.setattr(config, "DEMO_MODE", True)
    rate_limit.reset()
    try:
        first = client.post("/api/v1/chat/stream", json={"message": "你好", "thread_id": "rl"})
        second = client.post("/api/v1/chat/stream", json={"message": "你好", "thread_id": "rl"})
        assert first.status_code == 200
        assert second.status_code == 429
        assert "频繁" in second.json()["detail"]
    finally:
        rate_limit.reset()


def test_upload_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 1)
    rate_limit.reset()
    try:
        files = {"file": ("a.png", b"fake-png", "image/png")}
        first = client.post("/api/v1/files/upload", files=files)
        second = client.post("/api/v1/files/upload", files=files)
        assert first.status_code == 200
        assert second.status_code == 429
    finally:
        rate_limit.reset()
