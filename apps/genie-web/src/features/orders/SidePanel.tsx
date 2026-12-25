import { useCallback, useEffect, useState } from "react";
import { commerce, type Cart } from "../../lib/api";
import CartSummary from "../cart/CartSummary";

type Order = { id: string; restaurant_name: string; total: string; status: string };
type Tracking = { status: string; timeline: { status: string; at: string }[]; estimated_delivery_at: string | null; can_cancel: boolean };

const STEPS: Record<string, string> = {
  PLACED: "Placed", ACCEPTED: "Accepted", PREPARING: "Preparing",
  OUT_FOR_DELIVERY: "Out for delivery", DELIVERED: "Delivered", CANCELLED: "Cancelled",
};
const time = (value: string) => new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

/** Cart and latest order. `version` changes whenever the chat may have changed them. */
export default function SidePanel({ token, version }: { token: string; version: number }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [tracking, setTracking] = useState<Tracking | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setCart(await commerce<Cart>(token, "/cart"));
      const [latest] = await commerce<Order[]>(token, "/orders");
      setOrder(latest ?? null);
      setTracking(latest ? await commerce<Tracking>(token, `/orders/${latest.id}/tracking`) : null);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [token]);

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 15000); // follows the order status
    return () => clearInterval(timer);
  }, [load, version]);

  async function change(path: string, method: string, body?: unknown) {
    try {
      await commerce(token, path, method, body);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <aside className="space-y-4 overflow-y-auto py-3 text-sm md:w-80">
      {error && <p role="alert" className="text-chili">{error}</p>}
      <section className="rounded-lg bg-white p-3">
        <h2 className="mb-1 text-base font-bold text-leaf">Your cart</h2>
        {cart?.items.length ? (
          <CartSummary cart={cart} onQuantity={(id, n) => change(`/cart/items/${id}`, n ? "PATCH" : "DELETE", n ? { quantity: n } : undefined)} />
        ) : <p>Empty. Ask Genie to add a dish.</p>}
      </section>
      {order && tracking && (
        <section className="rounded-lg bg-white p-3">
          <h2 className="text-base font-bold text-leaf">Latest order</h2>
          <p>{order.restaurant_name}, ₹{order.total}</p>
          <ol className="my-2 border-l-4 border-haldi pl-3">
            {tracking.timeline.map((t) => <li key={t.status}>{STEPS[t.status] ?? t.status} at {time(t.at)}</li>)}
          </ol>
          {tracking.estimated_delivery_at && tracking.status !== "DELIVERED" && <p>Expected by {time(tracking.estimated_delivery_at)} (simulated)</p>}
          {tracking.can_cancel && (
            <button className="mt-2 text-chili underline" onClick={() => {
              if (!asking) return setAsking(true);
              setAsking(false);
              void change(`/orders/${order.id}/cancel`, "POST");
            }}>{asking ? "Click again to cancel the order" : "Cancel order"}</button>
          )}
        </section>
      )}
    </aside>
  );
}
