from app import config


def test_upload_png_saves_file(client, isolated_config):
    payload = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    response = client.post(
        "/api/v1/files/upload",
        files={"file": ("test.png", payload, "image/png")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["url"].startswith("/uploads/")
    assert data["url"].endswith(".png")
    assert data["size"] == len(payload)
    saved = config.UPLOAD_DIR / data["filename"]
    assert saved.is_file()
    assert saved.read_bytes() == payload


def test_upload_rejects_invalid_extension(client):
    response = client.post(
        "/api/v1/files/upload",
        files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "只支持" in response.json()["detail"]


def test_upload_rejects_empty_file(client):
    response = client.post(
        "/api/v1/files/upload",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400
    assert "文件为空" in response.json()["detail"]


def test_upload_rejects_oversized_file(client):
    # isolated_config sets MAX_UPLOAD_MB = 1
    payload = b"0" * (1024 * 1024 + 1)
    response = client.post(
        "/api/v1/files/upload",
        files={"file": ("big.png", payload, "image/png")},
    )
    assert response.status_code == 413


def test_upload_rejects_when_storage_backend_is_oss(client, monkeypatch):
    monkeypatch.setattr(config, "STORAGE_BACKEND", "oss")
    response = client.post(
        "/api/v1/files/upload",
        files={"file": ("test.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert response.status_code == 400
    assert "local" in response.json()["detail"]
