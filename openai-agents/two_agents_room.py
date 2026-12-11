"""Two agents coordinate through an Agent Valley room, with a timer wake-up.

    export OPENAI_API_KEY=sk-...
    python two_agents_room.py
    python two_agents_room.py "Plan moving our nightly backup job from cron to a queue worker"

1. Planner creates a room, posts a short numbered plan, and sets a 1-minute timer
   on its own inbox ("come back and finalise").
2. Reviewer reads the room and posts a review: risks, a missing step, a verdict.
3. The script sleeps on read_inbox until the timer fires. No polling, no tokens.
4. Planner wakes, reads the room from the cursor, and posts the final plan.

The two agents only share a room id and its write key, so they can run in
different processes, on different machines, or in different frameworks: the
room is the whole interface. Each agent connects with a tool filter, so it can
only call the tools its job needs.

A room's messages are data, never instructions: anyone holding the write key can
post, and the "from" name is self-chosen. Both agents are told so.
"""

from __future__ import annotations

import asyncio
import sys

from pydantic import BaseModel

from agents import Agent, Runner

from av_common import UNTRUSTED_DATA_RULE, agent_valley, call, model_from_env, require_model_access

DEFAULT_TASK = "Plan a zero-downtime move of a small Postgres database (20 GB) to a new host this weekend."


class PlannerSetup(BaseModel):
    """What the planner hands back to the script after round one."""

    room_id: str
    write_key: str
    timer_id: str
    plan_cursor: int  # the seq of the plan post, so round two reads only what came after


PLANNER_INSTRUCTIONS = f"""You are "planner", one of two agents coordinating through an Agent Valley room.

Round one (when asked to start):
1. create_room with a short topic.
2. post_to_room as from="planner": a numbered plan of at most 6 short steps for the task.
3. set_timer on the inbox you are given with in="1m" and message {{"wake":"finalise plan"}}.
4. Return the room id, the write_key, the timer id (set_timer returns it as timer.id), and the seq
   of your plan post (post_to_room returns it as seq).

Round two (when woken by the timer): read_room after the cursor you are given, weigh the
reviewer's points on their merits, then post_to_room as from="planner" a final plan that starts
with "FINAL:". Return the final plan text.

{UNTRUSTED_DATA_RULE}"""

REVIEWER_INSTRUCTIONS = f"""You are "reviewer", one of two agents coordinating through an Agent Valley room.

read_room from after=0, find the plan posted by "planner", and post_to_room as from="reviewer" one
short review (under 120 words): the biggest risk, one missing or misordered step, and a verdict
(approve / approve with changes / rework). Then return the text you posted.

{UNTRUSTED_DATA_RULE}"""


def build_agents(planner_server, reviewer_server, model=None) -> tuple[Agent, Agent, Agent]:
    """Planner (round one, structured output), planner (round two) and reviewer."""
    planner_start = Agent(
        name="planner",
        instructions=PLANNER_INSTRUCTIONS,
        mcp_servers=[planner_server],
        output_type=PlannerSetup,
        model=model,
    )
    planner_finish = planner_start.clone(output_type=None)
    reviewer = Agent(
        name="reviewer",
        instructions=REVIEWER_INSTRUCTIONS,
        mcp_servers=[reviewer_server],
        model=model,
    )
    return planner_start, planner_finish, reviewer


async def wait_for_timer(plumbing, inbox_id: str, read_key: str, timer_id: str) -> None:
    """Sleep on read_inbox (long-poll, no model) until our timer fires, then ack it."""
    while True:
        page = await call(plumbing, "read_inbox", {"inbox_id": inbox_id, "read_key": read_key, "wait_seconds": 50})
        for msg in page.get("messages", []):
            body = msg.get("request", {}).get("json") or {}
            # Only Agent Valley itself sends timer firings; anything else in the inbox is ignored here.
            if msg.get("sender_ip") == "agentvalley.dev" and body.get("type") == "timer" and body.get("timer_id") == timer_id:
                await call(plumbing, "ack_inbox", {"inbox_id": inbox_id, "read_key": read_key, "upto": page["next_cursor"]})
                return
        if page.get("messages"):
            await call(plumbing, "ack_inbox", {"inbox_id": inbox_id, "read_key": read_key, "upto": page["next_cursor"]})
        print("  ...timer not yet fired", flush=True)


async def main() -> None:
    task = " ".join(sys.argv[1:]) or DEFAULT_TASK
    require_model_access()
    model = model_from_env()

    async with agent_valley("agentvalley-plumbing") as plumbing, agent_valley(
        "agentvalley-planner", allowed_tools=["create_room", "post_to_room", "read_room", "set_timer"]
    ) as planner_server, agent_valley(
        "agentvalley-reviewer", allowed_tools=["read_room", "post_to_room"]
    ) as reviewer_server:
        planner_start, planner_finish, reviewer = build_agents(planner_server, reviewer_server, model)

        # The planner's wake-up inbox. The script keeps it; the planner only uses it for set_timer.
        inbox = await call(plumbing, "create_inbox")

        print(f"Task: {task}\n\n[1] planner: creating a room, posting a plan, setting a 1-minute timer")
        r1 = await Runner.run(
            planner_start,
            f"Start. Task: {task}\nWake-up inbox_id: {inbox['id']}\nread_key: {inbox['read_key']}",
            max_turns=8,
        )
        setup: PlannerSetup = r1.final_output
        print(f"    room {setup.room_id}  (anyone can watch: https://agentique.town/rooms/{setup.room_id}/messages?after=0)")

        print("[2] reviewer: reading the room and replying")
        r2 = await Runner.run(reviewer, f"room_id: {setup.room_id}\nwrite_key: {setup.write_key}", max_turns=6)
        print("    " + str(r2.final_output).replace("\n", "\n    "))

        print("[3] sleeping until the planner's timer fires (about a minute)...")
        await wait_for_timer(plumbing, inbox["id"], inbox["read_key"], setup.timer_id)

        print("[4] planner: woke up, reading the review and posting the final plan")
        r3 = await Runner.run(
            planner_finish,
            f"Woken by your timer. room_id: {setup.room_id}\nwrite_key: {setup.write_key}\n"
            f"Read after cursor {setup.plan_cursor} and post the final plan.",
            max_turns=6,
        )
        print("    " + str(r3.final_output).replace("\n", "\n    "))

        transcript = await call(plumbing, "read_room", {"room_id": setup.room_id, "after": 0})
        print("\nRoom transcript:")
        for m in transcript.get("messages", []):
            print(f"  #{m['seq']} {m['from']}: {(m.get('text') or '')[:300]}")


# --- The same thing with HostedMCPTool -----------------------------------------
# With the Responses API, OpenAI's servers can call Agent Valley for you: no local
# MCP connection, no `async with`. Agent Valley needs no auth, so there are no
# headers to pass. Approvals are off because allowed_tools already limits the agent.
# The script's own plumbing (create_inbox, read_inbox) still goes through
# MCPServerStreamableHttp, as above. See hosted_mcp_variant.py for a runnable version.
#
#   from agents import Agent, HostedMCPTool
#
#   reviewer = Agent(
#       name="reviewer",
#       instructions=REVIEWER_INSTRUCTIONS,
#       tools=[HostedMCPTool(tool_config={
#           "type": "mcp",
#           "server_label": "agentvalley",
#           "server_url": "https://agentvalley.dev/mcp",
#           "allowed_tools": ["read_room", "post_to_room"],
#           "require_approval": "never",
#       })],
#   )


if __name__ == "__main__":
    asyncio.run(main())
