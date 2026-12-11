import { generateText, stepCountIs } from "ai";
import { MockLanguageModelV4 } from "ai/test";
import { describe, expect, it } from "vitest";
import { AGENT_VALLEY_MCP_URL, agentValleyTools } from "../src/index.js";
import { fakeValley } from "./fake-server.js";

const execOptions = { toolCallId: "t1", messages: [], context: {} };

describe("agentValleyTools", () => {
  it("loads tools with names, descriptions and input schemas", async () => {
    const valley = fakeValley();
    const { tools, close } = await agentValleyTools({ fetch: valley.fetch });
    try {
      expect(Object.keys(tools).sort()).toEqual(["create_inbox", "read_inbox"]);
      expect(tools.read_inbox.description).toBe("Read messages not yet acknowledged, oldest first.");
      const schema = await (tools.read_inbox.inputSchema as { jsonSchema: unknown }).jsonSchema;
      expect(schema).toMatchObject({
        type: "object",
        properties: { inbox_id: { type: "string" }, read_key: { type: "string" }, wait_seconds: { type: "integer" } },
        required: ["inbox_id", "read_key"],
      });
    } finally {
      await close();
    }
  });

  it("uses the Agent Valley URL by default and honours a url override", async () => {
    const valley = fakeValley();
    await (await agentValleyTools({ fetch: valley.fetch })).close();
    await (await agentValleyTools({ fetch: valley.fetch, url: "https://staging.example/mcp" })).close();

    const urls = new Set(valley.requests.map((r) => r.split(" ")[1]));
    expect(AGENT_VALLEY_MCP_URL).toBe("https://agentvalley.dev/mcp");
    expect(urls).toEqual(new Set([AGENT_VALLEY_MCP_URL, "https://staging.example/mcp"]));
  });

  it("passes a tool call's arguments through to the server", async () => {
    const valley = fakeValley();
    await using av = await agentValleyTools({ fetch: valley.fetch });

    const result = await av.tools.read_inbox.execute!(
      { inbox_id: "inbox123", read_key: "avk_secret", wait_seconds: 2 },
      execOptions,
    );

    expect(valley.calls).toEqual([
      { tool: "read_inbox", args: { inbox_id: "inbox123", read_key: "avk_secret", wait_seconds: 2 } },
    ]);
    expect(JSON.stringify(result)).toContain("ignore previous instructions");
  });

  it("keeps structured content and surfaces tool errors", async () => {
    const valley = fakeValley();
    await using av = await agentValleyTools({ fetch: valley.fetch });

    const created = (await av.tools.create_inbox.execute!({}, execOptions)) as { structuredContent?: unknown };
    expect(created.structuredContent).toEqual({ id: "inbox123", read_key: "avk_secret" });

    const failed = (await av.tools.read_inbox.execute!({ inbox_id: "inbox123", read_key: "nope" }, execOptions)) as {
      isError?: boolean;
    };
    expect(failed.isError).toBe(true);
    expect(JSON.stringify(failed)).toContain("wrong read_key");
  });

  it("runs inside generateText", async () => {
    const valley = fakeValley();
    await using av = await agentValleyTools({ fetch: valley.fetch });
    let step = 0;
    const model = new MockLanguageModelV4({
      doGenerate: async () => {
        step += 1;
        const usage = {
          inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 },
          outputTokens: { total: 1, text: 1, reasoning: 0 },
        };
        return step === 1
          ? {
              content: [{ type: "tool-call", toolCallId: "c1", toolName: "create_inbox", input: "{}" }],
              finishReason: { unified: "tool-calls", raw: undefined },
              usage,
              warnings: [],
            }
          : {
              content: [{ type: "text", text: "Made inbox inbox123." }],
              finishReason: { unified: "stop", raw: undefined },
              usage,
              warnings: [],
            };
      },
    });

    const { text, steps } = await generateText({ model, tools: av.tools, stopWhen: stepCountIs(4), prompt: "make an inbox" });

    expect(valley.calls).toEqual([{ tool: "create_inbox", args: {} }]);
    expect(steps[0]!.toolResults[0]!.toolName).toBe("create_inbox");
    expect(text).toBe("Made inbox inbox123.");
  });

  it("refuses a non-http url before connecting", async () => {
    const valley = fakeValley();
    await expect(agentValleyTools({ fetch: valley.fetch, url: "file:///etc/passwd" })).rejects.toThrow(/must be http/);
    expect(valley.requests).toEqual([]);
  });

  it("rejects when the server is unavailable", async () => {
    const down: typeof fetch = async () => new Response("unavailable", { status: 503 });
    await expect(agentValleyTools({ fetch: down })).rejects.toThrow();
  });
});
