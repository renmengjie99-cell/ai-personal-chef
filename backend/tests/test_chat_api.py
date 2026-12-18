def test_health_and_config(client):
    health = client.get("/health")
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["demo_mode"] is True
    assert health_data["storage_backend"] == "local"

    cfg = client.get("/api/v1/config")
    assert cfg.status_code == 200
    assert cfg.json()["demo_mode"] is True
    assert cfg.json()["storage_backend"] == "local"
    assert cfg.json()["max_upload_mb"] == 1


def test_demo_stream_history_and_clear(client):
    thread_id = "test-history"
    response = client.post(
        "/api/v1/chat/stream",
        json={"message": "你好", "thread_id": thread_id},
    )
    assert response.status_code == 200
    assert "演示模式" in response.text

    history = client.get("/api/v1/chat/messages", params={"thread_id": thread_id})
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[0]["content"] == "你好"

    deleted = client.delete("/api/v1/chat/messages", params={"thread_id": thread_id})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True

    after = client.get("/api/v1/chat/messages", params={"thread_id": thread_id})
    assert after.json()["messages"] == []


def test_demo_stream_with_image_uses_image_fixture(client):
    response = client.post(
        "/api/v1/chat/stream",
        json={
            "message": "帮我看看",
            "image_url": "/uploads/demo.png",
            "thread_id": "test-image",
        },
    )
    assert response.status_code == 200
    assert "番茄炒蛋" in response.text


def test_chat_validation_errors(client):
    empty = client.post("/api/v1/chat/stream", json={"message": "   ", "thread_id": "t"})
    assert empty.status_code == 400
    assert "不能同时为空" in empty.json()["detail"]

    long_msg = client.post(
        "/api/v1/chat/stream",
        json={"message": "x" * 2001, "thread_id": "t"},
    )
    assert long_msg.status_code == 400

    bad_url = client.post(
        "/api/v1/chat/stream",
        json={"message": "hi", "image_url": "file:///etc/passwd", "thread_id": "t"},
    )
    assert bad_url.status_code == 400
    assert "图片地址" in bad_url.json()["detail"]

    empty_thread = client.post(
        "/api/v1/chat/stream",
        json={"message": "hi", "thread_id": "  "},
    )
    assert empty_thread.status_code == 400
    assert "thread_id" in empty_thread.json()["detail"]


def test_oss_presign_returns_503_when_not_configured(client, monkeypatch):
    from app.api.v1 import oss as oss_module

    monkeypatch.setattr(oss_module, "OSS_BUCKET", "")
    response = client.get("/api/v1/oss/presign", params={"filename": "a.png"})
    assert response.status_code == 503
    assert "OSS" in response.json()["detail"]


def test_demo_store_uses_isolated_db(client, isolated_config):
    from app import demo_store

    demo_store.add("store-test", "user", "hi")
    assert demo_store.get("store-test") == [{"role": "user", "content": "hi"}]
    demo_store.clear("store-test")
    assert demo_store.get("store-test") == []
    assert (isolated_config / "db" / "demo_history.db").is_file()
