import { useEffect, useId, useState } from "react";
import { submitQuestion } from "../api/client";
import { navigate, seedResult } from "../handoff";
import { Button, Checking, FieldError, PageShell } from "../components/ui";

export function QuestionForm() {
  const errorId = useId();
  const [question, setQuestion] = useState("");
  const [alert, setAlert] = useState("");
  const [checking, setChecking] = useState(false);
  const emptyAlert = alert === "Enter a question before submitting.";

  useEffect(() => {
    document.title = "Ask a question";
  }, []);

  async function onSubmit() {
    if (question === "") {
      setAlert("Enter a question before submitting.");
      return;
    }
    setAlert("");
    setChecking(true);
    try {
      const result = await submitQuestion(question);
      seedResult(result.question_id, result);
      navigate(`/customer/questions/${encodeURIComponent(result.question_id)}`);
    } catch {
      setChecking(false);
      setAlert("The question was not submitted. Try again.");
    }
  }

  return (
    <PageShell roleLabel="Mortgage customer">
      <h1>Ask a question</h1>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!checking) {
            void onSubmit();
          }
        }}
      >
        <div className="field">
          <label htmlFor="question">Question</label>
          <textarea
            id="question"
            name="question"
            rows={6}
            value={question}
            readOnly={checking}
            aria-invalid={emptyAlert || undefined}
            aria-describedby={alert ? errorId : undefined}
            onChange={(event) => {
              setQuestion(event.target.value);
              setAlert("");
            }}
          />
        </div>
        {alert ? <FieldError id={errorId}>{alert}</FieldError> : null}
        {checking ? <Checking>Checking your question…</Checking> : null}
        <Button type="submit" disabled={checking}>
          Submit question
        </Button>
      </form>
    </PageShell>
  );
}
