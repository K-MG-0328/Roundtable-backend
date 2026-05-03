from httpx import AsyncClient


async def test_providers_health_returns_all_three_with_configured_flag(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/v1/brainstorm/health/providers")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True

    providers = body["data"]["providers"]
    assert len(providers) == 3
    names = {p["provider"] for p in providers}
    assert names == {"ANTHROPIC", "OPENAI", "GOOGLE"}

    # 각 프로바이더는 configured 필드와 model 필드를 갖는다
    for p in providers:
        assert isinstance(p["configured"], bool)
        assert isinstance(p["model"], str) and p["model"]

    # all_configured는 세 개 모두의 AND
    assert isinstance(body["data"]["all_configured"], bool)


async def test_list_personas_returns_six_planning_roles(client: AsyncClient) -> None:
    response = await client.get("/api/v1/brainstorm/personas")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True

    personas = body["data"]
    assert len(personas) == 6
    ids = {p["id"] for p in personas}
    assert ids == {
        "proposer",
        "user_advocate",
        "business_critic",
        "engineering_realist",
        "risk_analyst",
        "synthesizer",
    }
    # 종합자는 항상 포함되어야 하므로 client에서도 식별 가능해야 한다.
    synthesizers = [p for p in personas if p["is_synthesizer"]]
    assert len(synthesizers) == 1
    assert synthesizers[0]["id"] == "synthesizer"
