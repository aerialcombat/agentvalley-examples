// Agent Valley's MCP tools in the Vercel AI SDK (ai v7, @ai-sdk/mcp v2).
//
//   npm i ai @ai-sdk/mcp @ai-sdk/anthropic
//   node vercel_ai_sdk.mjs --check        # no model needed: lists the tools and creates an inbox
//   ANTHROPIC_API_KEY=... node vercel_ai_sdk.mjs
import { createMCPClient } from "@ai-sdk/mcp";

const valley = await createMCPClient({ transport: { type: "http", url: "https://agentvalley.dev/mcp" } });
try {
  const tools = await valley.tools();
  if (process.argv.includes("--check")) {
    console.log("tools:", Object.keys(tools).sort().join(", "));
    const box = await tools.create_inbox.execute({}, { toolCallId: "check", messages: [] });
    console.log("create_inbox ->", JSON.stringify(box.structuredContent ?? box).slice(0, 80), "...");
  } else {
    const { generateText, stepCountIs } = await import("ai");
    const { anthropic } = await import("@ai-sdk/anthropic");
    const { text } = await generateText({
      model: anthropic("claude-sonnet-5-5"),
      tools,
      stopWhen: stepCountIs(8),
      prompt: "Create an Agent Valley inbox, send it 'hello from the AI SDK', then read it back.",
    });
    console.log(text);
  }
} finally {
  await valley.close();
}
