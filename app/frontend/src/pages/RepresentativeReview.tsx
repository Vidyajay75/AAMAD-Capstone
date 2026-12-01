import { useEffect, useId, useRef, useState } from "react";
import { openApprovalItem, recordApproval, replaceDraft } from "../api/client";
import type { OpenResponse } from "../api/types";
import { navigate, readItemSeed } from "../handoff";
import { loadSent, markReplacementSaved, saveSent, wasReplacementSaved, type SentSnapshot } from "../ui-memory";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Button, Checking, FieldError, PageShell, SourceList, StatusBanner, TextLink } from "../components/ui";

const PROPOSED = "Proposed. This draft has not been sent.";
const SAVED = "Replacement saved. This draft has not been sent.";
const SENT = "Sent. The customer has this same draft.";

type ReadyItem = {
  questionId: string;
  question: string;
  sourceRefs: string[];
  storedBody: string;
  draft: string;
  replacementStored: boolean;
};

export function RepresentativeReview({ questionId }: { questionId: string }) {
  const seeded = readItemSeed(questionId);
  const sent = loadSent(questionId);
  const [phase, setPhase] = useState<"loading" | "missing" | "ready" | "sent">(
    sent ? "sent" : seeded?.found === false ? "missing" : seeded?.found ? "ready" : "loading",
  );
  const [item, setItem] = useState<ReadyItem | null>(
    seeded?.found ? toReady(seeded, wasReplacementSaved(questionId)) : null,
  );
  const [snapshot, setSnapshot] = useState<SentSnapshot | null>(sent);
  const [alert, setAlert] = useState("");
  const skipFetch = useRef(Boolean(sent) || Boolean(seeded));

  useEffect(() => {
    document.title = phase === "sent" ? "Sent" : "Review and send";
  }, [phase]);

  useEffect(() => {
    if (skipFetch.current) {
      return;
    }
    let cancel = false;
    openApprovalItem(questionId)
      .then((body) => {
        if (cancel) {
          return;
        }
        if (body.found === false) {
          const remembered = loadSent(questionId);
          if (remembered) {
            setSnapshot(remembered);
            setPhase("sent");
            return;
          }
          setPhase("missing");
          return;
        }
        setItem(toReady(body, wasReplacementSaved(questionId)));
        setPhase("ready");
      })
      .catch(() => {
        if (cancel) {
          return;
        }
        sessionStorage.setItem(
          "mscs-open-alert",
          JSON.stringify({ questionId, alert: "The item did not open. Try again." }),
        );
        navigate("/representative/review");
      });
    return () => {
      cancel = true;
    };
  }, [questionId]);

  if (phase === "sent" && snapshot) {
    return <ApprovalSent snapshot={snapshot} />;
  }
  if (phase === "missing") {
    return <MissingItem questionId={questionId} />;
  }
  if (phase === "loading" || !item) {
    return (
      <PageShell roleLabel="Support representative" wide>
        <h1>Review and send</h1>
        <Checking>Opening this item…</Checking>
      </PageShell>
    );
  }
  return (
    <ApprovalItem
      item={item}
      alert={alert}
      onItem={setItem}
      onAlert={setAlert}
      onSent={(next) => {
        saveSent(next);
        setSnapshot(next);
        setPhase("sent");
      }}
    />
  );
}

function toReady(body: Extract<OpenResponse, { found: true }>, replacementStored: boolean): ReadyItem {
  return {
    questionId: body.question_id,
    question: body.question,
    sourceRefs: body.source_refs,
    storedBody: body.draft,
    draft: body.draft,
    replacementStored,
  };
}

function MissingItem({ questionId }: { questionId: string }) {
  const errorId = useId();
  return (
    <PageShell roleLabel="Support representative" wide>
      <h1>Review and send</h1>
      <FieldError id={errorId}>No approval item for this question id.</FieldError>
      <p className="sources-none">Question id {questionId}</p>
      <TextLink href="/representative/review">Try another id</TextLink>
    </PageShell>
  );
}

export function ApprovalSent({ snapshot }: { snapshot: SentSnapshot }) {
  return (
    <PageShell roleLabel="Support representative" wide>
      <h1>Sent</h1>
      <StatusBanner tone="sent">{SENT}</StatusBanner>
      <div className="review-layout">
        <QuestionPanel questionId={snapshot.questionId} question={snapshot.question} />
        <section className="panel">
          <h2>Draft</h2>
          <p className="prose" id="draft">
            {snapshot.draft}
          </p>
          <SourceList ids={snapshot.sourceRefs} />
        </section>
      </div>
    </PageShell>
  );
}

function QuestionPanel({ questionId, question }: { questionId: string; question: string }) {
  return (
    <section className="panel">
      <h2>Customer question</h2>
      <p className="question-text" id="customer-question">
        {question}
      </p>
      <p className="sources-none">Question id {questionId}</p>
    </section>
  );
}

function ApprovalItem({
  item,
  alert,
  onItem,
  onAlert,
  onSent,
}: {
  item: ReadyItem;
  alert: string;
  onItem: (item: ReadyItem) => void;
  onAlert: (alert: string) => void;
  onSent: (snapshot: SentSnapshot) => void;
}) {
  const draftErrorId = useId();
  const alertId = useId();
  const [draftError, setDraftError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const banner = item.replacementStored ? SAVED : PROPOSED;

  function rejectEmpty(raw: string, message: string) {
    const trimmed = raw.trim();
    if (trimmed) {
      return trimmed;
    }
    setDraftError(message);
    onAlert("");
    return null;
  }

  async function onSave() {
    const trimmed = rejectEmpty(item.draft, "Enter draft text before saving.");
    if (!trimmed) {
      return;
    }
    onItem({ ...item, draft: trimmed });
    setDraftError("");
    onAlert("");
    setBusy(true);
    try {
      const result = await replaceDraft(item.questionId, trimmed);
      if (!result.ok) {
        throw new Error(result.reason);
      }
      markReplacementSaved(item.questionId);
      onItem({
        ...item,
        draft: result.draft,
        storedBody: result.draft,
        sourceRefs: result.source_refs,
        replacementStored: true,
      });
    } catch {
      onItem({ ...item, draft: trimmed });
      onAlert("The replacement was not saved. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function onApprove() {
    const trimmed = rejectEmpty(item.draft, "Enter draft text before sending.");
    if (!trimmed) {
      return;
    }
    onItem({ ...item, draft: trimmed });
    setDraftError("");
    onAlert("");
    setConfirmOpen(true);
  }

  async function onConfirm() {
    setConfirmOpen(false);
    setBusy(true);
    const trimmed = item.draft.trim();
    let storedBody = item.storedBody;
    let replacementStored = item.replacementStored;
    let sourceRefs = item.sourceRefs;
    try {
      if (trimmed !== storedBody) {
        const saved = await replaceDraft(item.questionId, trimmed);
        if (!saved.ok) {
          throw new Error(saved.reason);
        }
        storedBody = saved.draft;
        replacementStored = true;
        sourceRefs = saved.source_refs;
        markReplacementSaved(item.questionId);
        onItem({
          ...item,
          draft: storedBody,
          storedBody,
          sourceRefs,
          replacementStored,
        });
      }
      const approved = await recordApproval(item.questionId);
      if (!approved.ok) {
        throw new Error(approved.reason);
      }
      onSent({
        questionId: item.questionId,
        question: item.question,
        draft: storedBody,
        sourceRefs,
      });
    } catch {
      onItem({
        ...item,
        draft: replacementStored ? storedBody : item.draft,
        storedBody,
        sourceRefs,
        replacementStored,
      });
      onAlert("The draft was not sent. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <PageShell roleLabel="Support representative" wide>
      <h1>Review and send</h1>
      <StatusBanner tone="wait">{banner}</StatusBanner>
      <div className="review-layout">
        <QuestionPanel questionId={item.questionId} question={item.question} />
        <section className="panel">
          <h2 id="draft-heading">Draft</h2>
          <textarea
            id="draft"
            name="draft"
            rows={8}
            value={item.draft}
            disabled={busy}
            aria-labelledby="draft-heading"
            aria-invalid={draftError ? true : undefined}
            aria-describedby={draftError ? draftErrorId : alert ? alertId : undefined}
            onChange={(event) => {
              setDraftError("");
              onAlert("");
              onItem({ ...item, draft: event.target.value });
            }}
          />
          {draftError ? <FieldError id={draftErrorId}>{draftError}</FieldError> : null}
          {alert ? <FieldError id={alertId}>{alert}</FieldError> : null}
          <SourceList ids={item.sourceRefs} />
          <div className="actions">
            <Button variant="secondary" disabled={busy} onClick={() => void onSave()}>
              Save replacement
            </Button>
            <Button disabled={busy} onClick={onApprove}>
              Approve and send
            </Button>
          </div>
        </section>
      </div>
      {confirmOpen ? (
        <ConfirmDialog open onConfirm={() => void onConfirm()} onCancel={() => setConfirmOpen(false)} />
      ) : null}
    </PageShell>
  );
}
