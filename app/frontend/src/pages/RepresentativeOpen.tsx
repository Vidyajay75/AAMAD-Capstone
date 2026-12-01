import { useEffect, useId, useState } from "react";
import { openApprovalItem } from "../api/client";
import { navigate, seedItem } from "../handoff";
import { Button, FieldError, PageShell } from "../components/ui";

function takeOpenAlert() {
  try {
    const raw = sessionStorage.getItem("mscs-open-alert");
    if (!raw) {
      return null;
    }
    sessionStorage.removeItem("mscs-open-alert");
    return JSON.parse(raw) as { questionId: string; alert: string };
  } catch {
    return null;
  }
}

export function OpenItemForm() {
  const errorId = useId();
  const pending = takeOpenAlert();
  const [questionId, setQuestionId] = useState(pending?.questionId ?? "");
  const [alert, setAlert] = useState(pending?.alert ?? "");
  const [opening, setOpening] = useState(false);
  const emptyAlert = alert === "Enter a question id.";

  useEffect(() => {
    document.title = "Open an approval item";
  }, []);

  async function onOpen() {
    if (questionId.trim() === "") {
      setAlert("Enter a question id.");
      return;
    }
    const id = questionId.trim();
    setQuestionId(id);
    setAlert("");
    setOpening(true);
    try {
      const item = await openApprovalItem(id);
      seedItem(id, item);
      navigate(`/representative/review/${encodeURIComponent(id)}`);
    } catch {
      setOpening(false);
      setAlert("The item did not open. Try again.");
    }
  }

  return (
    <PageShell roleLabel="Support representative" wide>
      <h1>Open an approval item</h1>
      <form
        aria-busy={opening}
        onSubmit={(event) => {
          event.preventDefault();
          if (!opening) {
            void onOpen();
          }
        }}
      >
        <div className="field">
          <label htmlFor="question-id">Question id</label>
          <input
            id="question-id"
            name="question-id"
            type="text"
            value={questionId}
            disabled={opening}
            aria-invalid={emptyAlert || undefined}
            aria-describedby={alert ? errorId : undefined}
            onChange={(event) => {
              setQuestionId(event.target.value);
              setAlert("");
            }}
          />
        </div>
        {alert ? <FieldError id={errorId}>{alert}</FieldError> : null}
        <Button type="submit" disabled={opening}>
          Open
        </Button>
      </form>
    </PageShell>
  );
}
