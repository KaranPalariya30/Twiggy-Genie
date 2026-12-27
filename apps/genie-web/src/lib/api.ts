const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const AGENT = import.meta.env.VITE_AGENT_URL ?? "http://127.0.0.1:8002";

async function send(url: string, body: unknown, token?: string): Promise<Response> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(url, { method: "POST", headers, body: JSON.stringify(body) }).catch(() => {
    throw new Error("Cannot reach the server. Check that all three services are running.");
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    if (response.status === 401 && token) throw new Error("Your session ended. Log out and log in again.");
    throw new Error(typeof detail === "string" ? detail : detail?.[0]?.msg ?? "The request failed.");
  }
  return response;
}

export async function authenticate(mode: "login" | "register", body: unknown): Promise<string> {
  return (await (await send(`${API}/api/auth/${mode}`, body)).json()).access_token;
}

export type AgentEvent = { kind: string; data: any };

/** Reads the Server-Sent Events of one chat turn. */
export async function chat(token: string, message: string, onEvent: (e: AgentEvent) => void) {
  const response = await send(`${AGENT}/api/chat`, { message }, token);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop()!; // the last piece may be incomplete
    for (const block of blocks) {
      const kind = block.match(/^event: (.*)$/m)?.[1];
      const data = block.match(/^data: (.*)$/m)?.[1];
      if (kind && data) onEvent({ kind, data: JSON.parse(data) });
    }
  }
}

export async function decide(token: string, approvalId: string, approve: boolean) {
  await send(`${AGENT}/api/approvals/${approvalId}`, { approve }, token);
}

/** Cart and order calls go straight to the Commerce API, which checks everything again. */
export async function commerce<T>(token: string, path: string, method = "GET", body?: unknown): Promise<T> {
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
const response = await fetch(`${API}/api${cleanPath}`, {
  method,
  headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  body: body ? JSON.stringify(body) : undefined,
});
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(detail?.message ?? (typeof detail === "string" ? detail : "The request failed."));
  }
  return data;
}

export type Cart = {
  restaurant_name: string | null;
  items: { item_id: string; dish_id: string; name: string; quantity: number; line_total: string }[];
  subtotal: string; delivery_fee: string; total: string; eta_minutes: number | null;
  problems: string[]; budget: string | null; over_budget: boolean;
};
