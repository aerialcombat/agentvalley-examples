// Live test against the real Agent Valley server. Run with AGENTVALLEY_LIVE=1.
import { describe, expect, it } from "vitest";
import { agentValleyTools } from "../src/index.js";

describe.runIf(process.env.AGENTVALLEY_LIVE === "1")("live: agentvalley.dev", () => {
  it("lists tools and creates an inbox", async () => {
    await using av = await agentValleyTools();
    expect(Object.keys(av.tools)).toEqual(expect.arrayContaining(["create_inbox", "read_inbox", "send_message"]));

    const created = (await av.tools.create_inbox.execute!({}, { toolCallId: "live", messages: [], context: {} })) as {
      isError?: boolean;
      structuredContent?: { id: string; read_key: string };
    };
    expect(created.isError).toBeFalsy();
    expect(created.structuredContent?.read_key).toMatch(/^avk_/);

    const read = (await av.tools.read_inbox.execute!(
      { inbox_id: created.structuredContent!.id, read_key: created.structuredContent!.read_key },
      { toolCallId: "live2", messages: [], context: {} },
    )) as { isError?: boolean };
    expect(read.isError).toBeFalsy();
  }, 30_000);
});
