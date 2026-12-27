import { useState, type FormEvent } from "react";
import Chat from "./features/chat/Chat";
import { authenticate } from "./lib/api";

const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];
const CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("token"));
  const signIn = (value: string | null) => {
    if (value) sessionStorage.setItem("token", value);
    else sessionStorage.removeItem("token");
    setToken(value);
  };
  return token ? <Chat token={token} onLogout={() => signIn(null)} /> : <Login onToken={signIn} />;
}

function Login({ onToken }: { onToken: (token: string) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body: Record<string, unknown> = { email: form.get("email"), password: form.get("password") };
    if (mode === "register") {
      Object.assign(body, {
        diet: form.get("diet"), city: form.get("city"), allergens: form.getAll("allergens"),
        budget: form.get("budget") || null,
      });
    }
    try {
      onToken(await authenticate(mode, body));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main className="card mx-auto my-8 max-w-md p-8">
      <p className="text-5xl">🧞</p>
      <h1 className="brand text-4xl font-black">Twiggy Genie</h1>
      <p className="mb-6 mt-1">Say what you want to eat. You approve every order.</p>
      <form onSubmit={submit} className="space-y-3">
        <input className="field" name="email" type="email" placeholder="Email" aria-label="Email" required />
        <input className="field" name="password" type="password" placeholder="Password (8 or more characters)" aria-label="Password" minLength={8} required />
        {mode === "register" && (
          <>
            <select className="field" name="diet" aria-label="Diet" required defaultValue="">
              <option value="" disabled>Choose your diet</option>
              <option value="veg">Vegetarian</option><option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option>
            </select>
            <select className="field" name="city" aria-label="City">{CITIES.map((c) => <option key={c}>{c}</option>)}</select>
            <fieldset className="flex flex-wrap gap-3">
              <legend className="mb-1 font-semibold">Allergies (leave empty if none)</legend>
              {ALLERGENS.map((a) => (
                <label key={a}><input type="checkbox" name="allergens" value={a} /> {a.replace("_", " ")}</label>
              ))}
            </fieldset>
            <input className="field" name="budget" type="number" min="1" placeholder="Order budget in ₹ (optional)" aria-label="Order budget" />
          </>
        )}
        {error && <p role="alert" className="text-chili">{error}</p>}
        <button className="btn w-full">{mode === "login" ? "Log in" : "Create account"}</button>
      </form>
      <button className="mt-4 underline" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
        {mode === "login" ? "New here? Create an account" : "I already have an account"}
      </button>
    </main>
  );
}
