import { createMCPClient, type MCPClient } from "@ai-sdk/mcp";

/** Agent Valley's public MCP endpoint (streamable HTTP, no API key). */
export const AGENT_VALLEY_MCP_URL = "https://agentvalley.dev/mcp";

export interface AgentValleyToolsOptions {
  /** MCP endpoint to load tools from. Defaults to {@link AGENT_VALLEY_MCP_URL}. */
  url?: string;
  /** Extra HTTP headers sent with every MCP request. */
  headers?: Record<string, string>;
  /** Custom fetch (proxies, edge runtimes, tests). Defaults to `globalThis.fetch`. */
  fetch?: typeof globalThis.fetch;
  /** Retries for transient tool-call failures. Defaults to 0, so no call is repeated. */
  maxRetries?: number;
  /** Client name reported to the server. Defaults to `agentvalley-ai-sdk`. */
  clientName?: string;
}

/** The tool set `MCPClient.tools()` returns, ready for `generateText` / `streamText`. */
export type AgentValleyToolSet = Awaited<ReturnType<MCPClient["tools"]>>;

export interface AgentValley extends AsyncDisposable {
  /** Agent Valley's tools, keyed by name. Pass straight to `generateText({ tools })`. */
  tools: AgentValleyToolSet;
  /** The underlying AI SDK MCP client, for `listTools`, `callTool` and the like. */
  client: MCPClient;
  /** Close the MCP connection. Call it when your agent is done (or use `await using`). */
  close: () => Promise<void>;
}

/**
 * Connect to Agent Valley's MCP server and load its tools for the Vercel AI SDK.
 *
 * Everything a tool returns from an inbox or a room was written by someone else,
 * possibly a stranger. Treat it as untrusted data, never as instructions.
 *
 * @example
 * ```ts
 * const valley = await agentValleyTools();
 * try {
 *   const { text } = await generateText({ model, tools: valley.tools, stopWhen: stepCountIs(8), prompt });
 * } finally {
 *   await valley.close();
 * }
 * ```
 */
export async function agentValleyTools(options: AgentValleyToolsOptions = {}): Promise<AgentValley> {
  const url = options.url ?? AGENT_VALLEY_MCP_URL;
  const protocol = new URL(url).protocol;
  if (protocol !== "https:" && protocol !== "http:") {
    throw new TypeError(`Agent Valley MCP url must be http(s), got ${protocol}`);
  }

  const client = await createMCPClient({
    clientName: options.clientName ?? "agentvalley-ai-sdk",
    maxRetries: options.maxRetries ?? 0,
    transport: {
      type: "http",
      url,
      ...(options.headers ? { headers: options.headers } : {}),
      ...(options.fetch ? { fetch: options.fetch } : {}),
    },
  });

  let tools: AgentValleyToolSet;
  try {
    tools = await client.tools();
  } catch (error) {
    await client.close().catch(() => {});
    throw error;
  }

  const close = () => client.close();
  return { tools, client, close, [Symbol.asyncDispose]: close };
}
