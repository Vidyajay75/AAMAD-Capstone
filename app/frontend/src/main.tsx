import { createRoot } from "react-dom/client";
import { armFailure, resetStandIn } from "./api/client";
import { App } from "./App";
import "./styles/tokens.css";
import "./styles/app.css";

window.__mscsStandIn = { armFailure, resetStandIn };

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(<App />);
}
