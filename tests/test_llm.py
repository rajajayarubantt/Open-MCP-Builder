"""Check the installed LiteLLM interface without making a provider request."""
import pytest


@pytest.mark.asyncio
async def test_litellm_async_mock_completion(monkeypatch):
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from litellm import acompletion
    response = await acompletion(
        model="openai/gpt-4o-mini", messages=[{"role": "user", "content": "Test"}],
        mock_response="compatible", api_key="test-only",
    )
    assert response.choices[0].message.content == "compatible"
