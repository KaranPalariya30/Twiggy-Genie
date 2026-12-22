import React from "react";
import ReactDOM from "react-dom/client";

function App() {
  return (
    <main style={{ fontFamily: "system-ui", maxWidth: 760, margin: "4rem auto", padding: "1rem" }}>
      <h1>Genie by Twiggy</h1>
      <p>Your AI food-ordering assistant.</p>
      <p>Chat, tool traces and the live cart will appear here.</p>
    </main>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode><App /></React.StrictMode>,
);
