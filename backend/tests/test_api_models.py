import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


# ─── Provider CRUD ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_provider(client: AsyncClient):
    res = await client.post("/api/models/providers", json={
        "name": "OpenAI",
        "provider_type": "openai",
        "api_key": "sk-test-key-123",
    })
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "OpenAI"
    assert data["provider_type"] == "openai"
    assert data["has_api_key"] is True
    assert "id" in data


@pytest.mark.asyncio
async def test_create_duplicate_provider_fails(client: AsyncClient):
    await client.post("/api/models/providers", json={
        "name": "Anthropic",
        "provider_type": "anthropic",
    })
    res = await client.post("/api/models/providers", json={
        "name": "Anthropic",
        "provider_type": "anthropic",
    })
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_list_providers(client: AsyncClient):
    await client.post("/api/models/providers", json={
        "name": "Provider1",
        "provider_type": "openai",
    })
    await client.post("/api/models/providers", json={
        "name": "Provider2",
        "provider_type": "anthropic",
    })
    res = await client.get("/api/models/providers")
    assert res.status_code == 200
    assert len(res.json()) == 2


@pytest.mark.asyncio
async def test_get_provider(client: AsyncClient):
    create_res = await client.post("/api/models/providers", json={
        "name": "GetTest",
        "provider_type": "google",
    })
    provider_id = create_res.json()["id"]

    res = await client.get(f"/api/models/providers/{provider_id}")
    assert res.status_code == 200
    assert res.json()["name"] == "GetTest"


@pytest.mark.asyncio
async def test_get_nonexistent_provider_404(client: AsyncClient):
    res = await client.get("/api/models/providers/00000000-0000-0000-0000-000000000000")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_update_provider(client: AsyncClient):
    create_res = await client.post("/api/models/providers", json={
        "name": "UpdateMe",
        "provider_type": "openai",
    })
    provider_id = create_res.json()["id"]

    res = await client.patch(f"/api/models/providers/{provider_id}", json={
        "name": "Updated",
        "is_active": False,
    })
    assert res.status_code == 200
    assert res.json()["name"] == "Updated"
    assert res.json()["is_active"] is False


@pytest.mark.asyncio
async def test_delete_provider(client: AsyncClient):
    create_res = await client.post("/api/models/providers", json={
        "name": "DeleteMe",
        "provider_type": "openai",
    })
    provider_id = create_res.json()["id"]

    res = await client.delete(f"/api/models/providers/{provider_id}")
    assert res.status_code == 204

    get_res = await client.get(f"/api/models/providers/{provider_id}")
    assert get_res.status_code == 404


# ─── Model Config CRUD ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_model_config(client: AsyncClient):
    provider_res = await client.post("/api/models/providers", json={
        "name": "TestProvider",
        "provider_type": "openai",
        "api_key": "sk-test",
    })
    provider_id = provider_res.json()["id"]

    res = await client.post("/api/models/configs", json={
        "provider_id": provider_id,
        "name": "gpt-4o-test",
        "litellm_model": "openai/gpt-4o",
        "display_name": "GPT-4o",
        "max_tokens": 4096,
        "temperature": 0.0,
    })
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "gpt-4o-test"
    assert data["litellm_model"] == "openai/gpt-4o"
    assert data["display_name"] == "GPT-4o"


@pytest.mark.asyncio
async def test_list_model_configs(client: AsyncClient):
    provider_res = await client.post("/api/models/providers", json={
        "name": "ListProvider",
        "provider_type": "openai",
    })
    provider_id = provider_res.json()["id"]

    await client.post("/api/models/configs", json={
        "provider_id": provider_id,
        "name": "model-a",
        "litellm_model": "openai/gpt-4o",
    })
    await client.post("/api/models/configs", json={
        "provider_id": provider_id,
        "name": "model-b",
        "litellm_model": "openai/gpt-4o-mini",
    })

    res = await client.get("/api/models/configs")
    assert res.status_code == 200
    assert len(res.json()) == 2

    # Filter by provider
    filtered = await client.get(f"/api/models/configs?provider_id={provider_id}")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 2


@pytest.mark.asyncio
async def test_delete_model_config(client: AsyncClient):
    provider_res = await client.post("/api/models/providers", json={
        "name": "DelModelProvider",
        "provider_type": "openai",
    })
    provider_id = provider_res.json()["id"]

    model_res = await client.post("/api/models/configs", json={
        "provider_id": provider_id,
        "name": "del-model",
        "litellm_model": "openai/gpt-4o",
    })
    model_id = model_res.json()["id"]

    res = await client.delete(f"/api/models/configs/{model_id}")
    assert res.status_code == 204
