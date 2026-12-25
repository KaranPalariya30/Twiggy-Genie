import { useEffect, useRef, useState, type FormEvent } from "react";
import { chat, decide, type AgentEvent } from "../../lib/api";

type Item =
  | { type: "user" | "genie" | "error"; text: string }
  | { type: "tool"; name: string; status: "running" | "done" | "failed" | "waiting" };

const TOOLS: Record<string, string> = {
  search_restaurants: "Searching restaurants", get_menu: "Reading the menu", add_to_cart: "Updating your cart",
  view_cart: "Checking your cart", preview_order: "Preparing the order preview", place_order: "Placing your order",
  track_order: "Tracking your order", cancel_order: "Cancelling the order",
};
const STATUS = { running: "…", done: "done", failed: "failed", waiting: "waiting for your reply" };

/** Shows **bold** from the model; everything else stays plain text (never HTML). */
function Text({ value }: { value: string }) {
  return <>{value.split("**").map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))}</>;
}

export default function Chat({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [items, setItems] = useState<Item[]>([]);
  const [approval, setApproval] = useState<{ approval_id: string; message: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [input, setInput] = useState("");
  const end = useRef<HTMLDivElement>(null);
    useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [items, approval]);

  const add = (item: Item) => setItems((list) => [...list, item]);

  function onEvent({ kind, data }: AgentEvent) {
    if (kind === "tool_start") add({ type: "tool", name: data.name, status: "running" });
    if (kind === "tool_end") {
      const status = data.blocked ? "waiting" : data.ok ? "done" : "failed";
      setItems((list) => {
        const at = list.map((i) => i.type === "tool" && i.name === data.name && i.status === "running").lastIndexOf(true);
        const item: Item = { type: "tool", name: data.name, status };
        return at < 0 ? [...list, item] : list.map((old, i) => (i === at ? item : old));
      });
    }
    if (kind === "approval_required") setApproval(data);
    if (kind === "reply") add({ type: "genie", text: data.text });
    if (kind === "error") add({ type: "error", text: data.message });
    if (kind === "done") setApproval(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setBusy(true);
    add({ type: "user", text });
    try {
      await chat(token, text, onEvent);
    } catch (e) {
      add({ type: "error", text: (e as Error).message });
    } finally {
      setBusy(false);
      setApproval(null);
    }
  }

  async function answer(approve: boolean) {
    const id = approval!.approval_id;
    setApproval(null); // one click only
    try {
      await decide(token, id, approve);
    } catch (e) {
      add({ type: "error", text: (e as Error).message });
    }
  }

  return (
    <main className="mx-auto flex h-dvh max-w-2xl flex-col px-4">
      <header className="flex items-center justify-between py-3">
        <h1 className="text-2xl font-black text-leaf">Twiggy Genie</h1>
        <button className="underline" onClick={onLogout}>Log out</button>
      </header>
      <div className="flex-1 space-y-3 overflow-y-auto pb-4" aria-live="polite">
        {!items.length && <p>Try “Find spicy vegetarian food under ₹300 in 30 minutes”.</p>}
        {items.map((item, i) =>
          item.type === "tool" ? (
            <p key={i} className="text-sm text-leaf">{TOOLS[item.name] ?? item.name} ({STATUS[item.status]})</p>
          ) : (
            <p key={i} className={`w-fit max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 ${
              item.type === "user" ? "ml-auto bg-leaf text-white" : item.type === "error" ? "bg-white text-chili" : "bg-white"}`}>
              <Text value={item.text} />
            </p>
          ),
        )}
        {approval && (
          <section role="alertdialog" aria-label="Approve order" className="border-y-4 border-dashed border-haldi bg-white p-4">
            <p className="whitespace-pre-wrap tabular-nums">{approval.message}</p>
            <div className="mt-3 flex gap-3">
              <button className="btn" onClick={() => answer(true)}>Confirm order</button>
              <button className="btn !bg-chili" onClick={() => answer(false)}>Don’t order</button>
            </div>
          </section>
        )}
        <div ref={end} />
      </div>
      <form onSubmit={submit} className="flex gap-2 py-3">
        <input className="field" value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000}
          placeholder="What would you like to eat?" aria-label="Message" />
        <button className="btn" disabled={busy}>{busy ? "Working" : "Send"}</button>
      </form>
    </main>
  );
}
