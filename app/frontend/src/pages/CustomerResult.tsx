import { useEffect, useId, useRef, useState } from "react";
import { readQuestion } from "../api/client";
import type { CustomerView } from "../api/types";
import { toCustomerView } from "../api/types";
import { readResultSeed } from "../handoff";
import { loadVisibleResult, saveVisibleResult } from "../ui-memory";
import {
  Button,
  Checking,
  FieldError,
  PageShell,
  SourceList,
  StatusBanner,
  TextLink,
} from "../components/ui";

const WAITING_COPY =
  "Your question is waiting on representative review. You will see the answer here after a representative reviews it.";
const TECHNICAL_COPY = "We are facing a technical issue at this point. Check back later.";

export function CustomerResult({ questionId }: { questionId: string }) {
  const alertId = useId();
  const seed = readResultSeed(questionId);
  const seeded = seed ? toCustomerView(seed) : null;
  const initialSeed = useRef(seeded);
  const [view, setView] = useState<CustomerView | null>(seeded ?? loadVisibleResult(questionId));
  const [checking, setChecking] = useState(seeded === null);
  const [alert, setAlert] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    document.title = "Question result";
  }, []);

  useEffect(() => {
    const seededView = initialSeed.current;
    if (attempt === 0 && seededView) {
      saveVisibleResult(questionId, seededView);
      return;
    }
    let cancel = false;
    setChecking(true);
    setAlert("");
    readQuestion(questionId)
      .then((body) => {
        if (cancel) {
          return;
        }
        const next = toCustomerView(body);
        if (!next) {
          setChecking(false);
          setAlert("The check did not finish. Try again.");
          return;
        }
        setView(next);
        saveVisibleResult(questionId, next);
        setChecking(false);
      })
      .catch(() => {
        if (cancel) {
          return;
        }
        setChecking(false);
        setAlert("The check did not finish. Try again.");
      });
    return () => {
      cancel = true;
    };
  }, [attempt, questionId]);

  return (
    <PageShell roleLabel="Mortgage customer">
      <ResultBody
        view={view}
        checking={checking}
        alert={alert}
        alertId={alertId}
        onRecheck={() => setAttempt((value) => value + 1)}
      />
    </PageShell>
  );
}

function ResultBody({
  view,
  checking,
  alert,
  alertId,
  onRecheck,
}: {
  view: CustomerView | null;
  checking: boolean;
  alert: string;
  alertId: string;
  onRecheck: () => void;
}) {
  if (!view) {
    return (
      <>
        <h1>Question result</h1>
        {checking ? <Checking>Checking for an answer…</Checking> : null}
        {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
        {!checking ? <Button onClick={onRecheck}>Check for an answer</Button> : null}
      </>
    );
  }

  if (view.kind === "unknown") {
    return (
      <>
        <h1>No result for this question id.</h1>
        {checking ? <Checking>Checking for an answer…</Checking> : null}
        {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
        <TextLink href="/customer">Ask a question</TextLink>
      </>
    );
  }

  if (view.kind === "technical_issue") {
    return (
      <>
        <h1 className="status status-danger">{TECHNICAL_COPY}</h1>
        {checking ? <Checking>Checking for an answer…</Checking> : null}
        {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
        <TextLink href="/customer">Ask a question</TextLink>
      </>
    );
  }

  if (view.kind === "waiting") {
    return (
      <>
        <h1>Waiting on review</h1>
        <StatusBanner tone="wait">{WAITING_COPY}</StatusBanner>
        {checking ? <Checking>Checking for an answer…</Checking> : null}
        {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
        <Button disabled={checking} onClick={onRecheck}>
          Check for an answer
        </Button>
      </>
    );
  }

  return (
    <>
      <h1>Answer</h1>
      <StatusBanner tone="sent">The answer was delivered.</StatusBanner>
      <p className="prose">{view.answer}</p>
      <SourceList ids={view.sourceRefs} />
      {checking ? <Checking>Checking for an answer…</Checking> : null}
      {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
      <TextLink href="/customer">Ask a question</TextLink>
    </>
  );
}
