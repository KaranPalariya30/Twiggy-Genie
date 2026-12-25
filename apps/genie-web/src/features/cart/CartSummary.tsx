import type { Cart } from "../../lib/api";

export default function CartSummary({ cart, onQuantity }: { cart: Cart; onQuantity?: (id: string, n: number) => void }) {
  return (
    <div className="space-y-1 tabular-nums">
      <p className="font-semibold">{cart.restaurant_name}</p>
      {cart.items.map((item) => (
        <div key={item.dish_id} className="flex items-center justify-between gap-2">
          <span className="flex-1">{item.quantity} × {item.name}</span>
          <span>₹{item.line_total}</span>
          {onQuantity && (
            <span className="flex gap-1">
              <button className="w-7 rounded border" aria-label={`Remove one ${item.name}`} onClick={() => onQuantity(item.item_id, item.quantity - 1)}>−</button>
              <button className="w-7 rounded border disabled:opacity-40" aria-label={`Add one ${item.name}`} disabled={item.quantity >= 20} onClick={() => onQuantity(item.item_id, item.quantity + 1)}>+</button>
            </span>
          )}
        </div>
      ))}
      <p className="border-t pt-1">Subtotal ₹{cart.subtotal}, delivery ₹{cart.delivery_fee}</p>
      <p className="text-lg font-bold">Total ₹{cart.total}</p>
      {cart.over_budget && <p className="text-chili">Over your budget of ₹{cart.budget}</p>}
      {cart.problems.map((p) => <p key={p} className="text-chili">{p}</p>)}
    </div>
  );
}
