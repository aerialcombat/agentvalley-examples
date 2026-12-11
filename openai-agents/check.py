"""Check the Agent Valley wiring with no model and no OpenAI key.

    python check.py                # about 5 s
    python check.py --with-timer   # also waits for a real 1-minute timer firing (~65 s)

Uses the SDK's own MCPServerStreamableHttp against the live server and checks:
- tools/list has every tool the examples use;
- create_inbox -> send_message -> read_inbox (a long-poll woken by the send) -> ack_inbox;
- create_room -> post_to_room -> read_room;
- each example's Agent objects build, and the tools the model would see through
  each tool filter (Agent.get_mcp_tools) are exactly the intended ones;
- the HostedMCPTool agent builds.
No model is called: Runner.run is never invoked.
"""

from __future__ import annotations

import asyncio
import sys
import time

from agents import Agent, HostedMCPTool, RunContextWrapper

from av_common import agent_valley, call

USED_TOOLS = {
    "create_inbox", "read_inbox", "ack_inbox", "send_message", "set_timer",
    "create_room", "post_to_room", "read_room",
}


def ok(msg: str) -> None:
    print(f"ok  {msg}")


async def tool_names_seen_by(agent: Agent) -> set[str]:
    return {t.name for t in await agent.get_mcp_tools(RunContextWrapper(context=None))}


async def main(with_timer: bool) -> None:
    import hosted_mcp_variant
    import two_agents_room
    import webhook_agent

    async with agent_valley("check-plumbing") as av:
        names = {t.name for t in await av.list_tools()}
        assert USED_TOOLS <= names, f"missing tools: {USED_TOOLS - names}"
        ok(f"tools/list: {len(names)} tools, includes all {len(USED_TOOLS)} the examples use")

        # Inbox round trip, including a long-poll that a send wakes up.
        inbox = await call(av, "create_inbox")
        for key in ("id", "url", "read_key", "expires_at"):
            assert inbox.get(key), f"create_inbox: no {key}"
        assert inbox["url"].endswith(inbox["id"]) and inbox["read_key"].startswith("avk_")
        ok(f"create_inbox -> {inbox['url']}")
        ik = {"inbox_id": inbox["id"], "read_key": inbox["read_key"]}

        empty = await call(av, "read_inbox", {**ik, "wait_seconds": 0})
        assert empty["messages"] == [], empty
        ok("read_inbox (wait 0) on a new inbox -> no messages")

        async def send_later():
            await asyncio.sleep(2)
            await call(av, "send_message", {"inbox_id": inbox["id"], "text": '{"event":"check.ping","n":1}', "json": True})

        t0 = time.monotonic()
        page, _ = await asyncio.gather(call(av, "read_inbox", {**ik, "wait_seconds": 30}), send_later())
        waited = time.monotonic() - t0
        assert len(page["messages"]) == 1, page
        msg = page["messages"][0]
        assert msg["untrusted"] is True and msg["verified"] is False
        assert msg["request"]["json"] == {"event": "check.ping", "n": 1}, msg["request"]
        assert waited < 25, f"long-poll did not wake on send ({waited:.1f}s)"
        ok(f"read_inbox (wait 30) woke after {waited:.1f}s with the sent message; untrusted=true verified=false")

        acked = await call(av, "ack_inbox", {**ik, "upto": page["next_cursor"]})
        after = await call(av, "read_inbox", {**ik, "wait_seconds": 0})
        assert after["messages"] == [], after
        ok(f"ack_inbox -> {acked}; inbox is empty again")

        # Room round trip.
        room = await call(av, "create_room", {"topic": "openai-agents check"})
        assert room.get("id") and room.get("write_key"), room
        posted = await call(av, "post_to_room", {"room_id": room["id"], "write_key": room["write_key"],
                                                 "from": "check", "text": "plan: 1. test", "data": {"step": 1}})
        read = await call(av, "read_room", {"room_id": room["id"], "after": 0})
        assert [m["text"] for m in read["messages"]] == ["plan: 1. test"], read
        assert read["messages"][0]["from"] == "check" and read["messages"][0]["data"] == {"step": 1}
        assert "seq" in posted, f"post_to_room returned no seq (two_agents_room relies on it): {posted}"
        ok(f"create_room/post_to_room/read_room -> seq {posted['seq']}, next_cursor {read['next_cursor']}")

        if with_timer:
            timer = await call(av, "set_timer", {**ik, "in": "1m", "message": {"wake": "finalise plan"}})
            timer_id = timer["timer"]["id"]  # set_timer returns {"inbox", "timer": {"id", "next", ...}, "note"}
            assert timer_id, timer
            ok(f"set_timer -> {timer_id}; waiting for it to fire...")
            t0 = time.monotonic()
            await asyncio.wait_for(two_agents_room.wait_for_timer(av, inbox["id"], inbox["read_key"], timer_id), 120)
            ok(f"timer fired and was recognised by two_agents_room.wait_for_timer after {time.monotonic() - t0:.0f}s")

    # Wiring: build every Agent the examples build, and check what the model would see.
    async with agent_valley("agentvalley", allowed_tools=["read_inbox"]) as for_model:
        summarizer = webhook_agent.build_summarizer(for_model)
        assert isinstance(summarizer, Agent)
        assert await tool_names_seen_by(summarizer) == {"read_inbox"}
        ok("webhook_agent: summarizer Agent builds; model sees only read_inbox")

    async with agent_valley("p", allowed_tools=["create_room", "post_to_room", "read_room", "set_timer"]) as ps, \
            agent_valley("r", allowed_tools=["read_room", "post_to_room"]) as rs:
        start, finish, reviewer = two_agents_room.build_agents(ps, rs)
        assert start.output_type is two_agents_room.PlannerSetup and finish.output_type is None
        assert await tool_names_seen_by(start) == {"create_room", "post_to_room", "read_room", "set_timer"}
        assert await tool_names_seen_by(finish) == await tool_names_seen_by(start)
        assert await tool_names_seen_by(reviewer) == {"read_room", "post_to_room"}
        ok("two_agents_room: planner (structured output) + reviewer build; tool filters match")

    hosted = hosted_mcp_variant.build_hosted_agent()
    (tool,) = hosted.tools
    assert isinstance(tool, HostedMCPTool) and tool.tool_config["server_url"].endswith("/mcp")
    ok("hosted_mcp_variant: HostedMCPTool agent builds (runs only on OpenAI's Responses API)")

    print("\nall checks passed (no model calls made)")


if __name__ == "__main__":
    asyncio.run(main("--with-timer" in sys.argv))
