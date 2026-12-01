import { useEffect, useState } from "react";
import { CustomerResult } from "./pages/CustomerResult";
import { QuestionForm } from "./pages/CustomerAsk";
import { OpenItemForm } from "./pages/RepresentativeOpen";
import { RepresentativeReview } from "./pages/RepresentativeReview";
import { PageShell, TextLink } from "./components/ui";
import { replace } from "./handoff";
import { readRole, roleLabel, type Role } from "./role";

type Route =
  | { kind: "redirect"; to: string }
  | { kind: "ask" }
  | { kind: "result"; questionId: string }
  | { kind: "open" }
  | { kind: "review"; questionId: string };

function routeOf(path: string): Route {
  if (path === "/" || path === "") {
    return { kind: "redirect", to: "/customer" };
  }
  if (path === "/customer") {
    return { kind: "ask" };
  }
  if (path.startsWith("/customer/questions/")) {
    const questionId = decodeURIComponent(path.slice("/customer/questions/".length));
    return questionId ? { kind: "result", questionId } : { kind: "redirect", to: "/customer" };
  }
  if (path === "/representative/review") {
    return { kind: "open" };
  }
  if (path.startsWith("/representative/review/")) {
    const questionId = decodeURIComponent(path.slice("/representative/review/".length));
    return questionId ? { kind: "review", questionId } : { kind: "redirect", to: "/representative/review" };
  }
  return { kind: "redirect", to: "/customer" };
}

function usePath() {
  const [path, setPath] = useState(() => window.location.pathname);
  useEffect(() => {
    const sync = () => setPath(window.location.pathname);
    window.addEventListener("popstate", sync);
    window.addEventListener("mscs-navigate", sync);
    return () => {
      window.removeEventListener("popstate", sync);
      window.removeEventListener("mscs-navigate", sync);
    };
  }, []);
  return path;
}

function Permission({ pageRole }: { pageRole: Role }) {
  const actor = readRole();
  useEffect(() => {
    document.title = "Wrong role";
  }, []);
  const sentence =
    pageRole === "representative"
      ? "This page is for a support representative."
      : "This page is for a mortgage customer.";
  const href = actor === "customer" ? "/customer" : "/representative/review";
  const label = actor === "customer" ? "Ask a question" : "Open an approval item";
  return (
    <PageShell roleLabel={roleLabel(actor)} wide={actor === "representative"}>
      <h1>{sentence}</h1>
      <TextLink href={href}>{label}</TextLink>
    </PageShell>
  );
}

export function App() {
  const path = usePath();
  const route = routeOf(path);
  const role = readRole();

  useEffect(() => {
    const next = routeOf(path);
    if (next.kind === "redirect") {
      replace(next.to);
    }
  }, [path]);

  if (route.kind === "redirect") {
    return null;
  }

  const pageRole: Role = route.kind === "open" || route.kind === "review" ? "representative" : "customer";
  if (role !== pageRole) {
    return <Permission pageRole={pageRole} />;
  }
  if (route.kind === "ask") {
    return <QuestionForm />;
  }
  if (route.kind === "result") {
    return <CustomerResult key={route.questionId} questionId={route.questionId} />;
  }
  if (route.kind === "open") {
    return <OpenItemForm />;
  }
  return <RepresentativeReview key={route.questionId} questionId={route.questionId} />;
}
