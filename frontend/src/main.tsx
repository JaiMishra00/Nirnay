import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const container = document.getElementById("root");
if (!container) {
  throw new Error("Missing React root element");
}

const root = createRoot(container);
if (import.meta.env.MODE === "tutorial" || window.location.pathname === "/tutorial") {
  void import("./pages/Tutorial").then(({ default: Tutorial }) => root.render(<Tutorial />));
} else {
  void import("./App").then(({ default: App }) => root.render(<StrictMode><App /></StrictMode>));
}
