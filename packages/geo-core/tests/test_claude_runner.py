import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from geo_core.claude_runner import run_agent


MOCK_RESPONSE_JSON = {
    "score": 72,
    "findings": [{"category": "technical", "severity": "HIGH", "title": "Test", "description": "desc", "fix": "fix"}],
    "recommendations": [],
    "raw_details": {},
}


@pytest.mark.asyncio
async def test_run_agent_returns_parsed_json(tmp_path):
    agent_file = tmp_path / "test-agent.md"
    agent_file.write_text("You are a test agent. Return JSON.")

    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=json.dumps(MOCK_RESPONSE_JSON))]

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("test-agent", {"url": "https://example.com"})

    assert result["score"] == 72
    assert len(result["findings"]) == 1


@pytest.mark.asyncio
async def test_run_agent_handles_timeout(tmp_path):
    agent_file = tmp_path / "slow-agent.md"
    agent_file.write_text("slow agent")

    import asyncio

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(side_effect=asyncio.TimeoutError())

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("slow-agent", {}, timeout=1.0)

    assert result["score"] == 0
    assert result["raw_details"]["error"] == "timeout"


@pytest.mark.asyncio
async def test_run_agent_handles_invalid_json(tmp_path):
    agent_file = tmp_path / "bad-agent.md"
    agent_file.write_text("bad agent")

    mock_message = MagicMock()
    mock_message.content = [MagicMock(text="This is not JSON at all")]

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("bad-agent", {})

    assert result["score"] == 0
    assert "error" in result["raw_details"]
