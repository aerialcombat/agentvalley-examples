"""Live test against the real Agent Valley server. Run with AGENTVALLEY_LIVE=1."""

from __future__ import annotations

import os

import pytest

from langchain_agentvalley import AgentValleyToolkit

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("AGENTVALLEY_LIVE") != "1", reason="set AGENTVALLEY_LIVE=1 to call agentvalley.dev"),
]


async def test_live_create_inbox_then_read_it() -> None:
    tools = {tool.name: tool for tool in await AgentValleyToolkit().aget_tools()}

    assert {"create_inbox", "read_inbox", "send_message"} <= set(tools)
    assert all(tool.description for tool in tools.values())

    created = await tools["create_inbox"].ainvoke({"name": "create_inbox", "args": {}, "id": "live-1", "type": "tool_call"})
    assert created.status == "success"
    inbox = created.artifact["structured_content"]
    assert inbox["id"] and inbox["read_key"].startswith("avk_")

    read = await tools["read_inbox"].ainvoke(
        {"name": "read_inbox", "args": {"inbox_id": inbox["id"], "read_key": inbox["read_key"]}, "id": "live-2", "type": "tool_call"}
    )
    assert read.status == "success", read.content


def test_live_sync_get_tools() -> None:
    tools = {tool.name: tool for tool in AgentValleyToolkit().get_tools()}

    content = tools["create_inbox"].invoke({})

    assert '"read_key"' in content[0]["text"]
