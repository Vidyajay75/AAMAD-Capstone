import { clearSeeds } from "../handoff";
import { roleHeader } from "../role";
import { clearUiMemory } from "../ui-memory";
import type { ApprovalResponse, OpenResponse, ReadResponse, ReplaceResponse, SubmitResponse } from "./types";

/**
 * In-browser stand-in for the Workflow API contract in SAD §4.
 * This module does not call a server, CrewAI, or a model.
 * @integration.eng replaces `client.ts` with the HTTP client.
 * Phrase matching below is only so the screens can be rendered before that wiring.
 */

const STORAGE_KEY = "mscs-stand-in";

type Row = {
  question: string;
  disposition: "supported" | "waiting" | "technical_issue";
  draft: string | null;
  sourceRefs: string[];
  replacementStored: boolean;
  approved: boolean;
};

const questions = new Map<string, Row>();
let sequence = 0;
let failNext: string | null = null;

const SUPPORTED_ANSWER =
  "A principal balance is the unpaid amount of the loan. This answer does not state the balance on one account.";
const WAITING_DRAFT = "A representative will review this question before any answer is sent.";

function persist() {
  sessionStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      sequence,
      questions: [...questions.entries()],
    }),
  );
}

function restore() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return;
    }
    const data = JSON.parse(raw) as { sequence?: number; questions?: [string, Row][] };
    sequence = data.sequence || 0;
    questions.clear();
    (data.questions || []).forEach(([id, row]) => {
      questions.set(id, row);
    });
  } catch {
    questions.clear();
  }
}

restore();

function wait() {
  return new Promise((resolve) => {
    setTimeout(resolve, 300);
  });
}

function consumeFailure(kind: string) {
  if (failNext !== kind) {
    return false;
  }
  failNext = null;
  return true;
}

function routeStandIn(question: string): Row["disposition"] {
  const text = question.toLowerCase();
  if (text.includes("technical issue")) {
    return "technical_issue";
  }
  if (text.includes("my loan") || text.includes("my account") || text.includes("my payment")) {
    return "waiting";
  }
  return "supported";
}

function sourceRefsFor(question: string) {
  const text = question.toLowerCase();
  if (text.includes("no article")) {
    return [];
  }
  if (text.includes("two articles")) {
    return ["SVC-GEN-04", "SVC-GEN-11"];
  }
  return ["SVC-GEN-04"];
}

export function armFailure(kind: string | null) {
  failNext = kind;
}

export function resetStandIn() {
  questions.clear();
  sequence = 0;
  failNext = null;
  sessionStorage.removeItem(STORAGE_KEY);
  clearSeeds();
  clearUiMemory();
}

export async function submitQuestion(question: string): Promise<SubmitResponse> {
  roleHeader();
  await wait();
  if (consumeFailure("submit")) {
    throw new Error("submit-failed");
  }
  const questionId = `q-${String(++sequence).padStart(4, "0")}`;
  const disposition = routeStandIn(question);
  const sourceRefs = sourceRefsFor(question);
  if (disposition === "technical_issue") {
    questions.set(questionId, {
      question,
      disposition,
      draft: null,
      sourceRefs,
      replacementStored: false,
      approved: false,
    });
    persist();
    return {
      question_id: questionId,
      disposition,
      reason_set: [],
      failure_identity: "technical_failure",
    };
  }
  if (disposition === "waiting") {
    questions.set(questionId, {
      question,
      disposition,
      draft: WAITING_DRAFT,
      sourceRefs,
      replacementStored: false,
      approved: false,
    });
    persist();
    return {
      question_id: questionId,
      disposition,
      reason_set: ["customer-specific loan information"],
    };
  }
  questions.set(questionId, {
    question,
    disposition: "supported",
    draft: SUPPORTED_ANSWER,
    sourceRefs,
    replacementStored: false,
    approved: true,
  });
  persist();
  return {
    question_id: questionId,
    disposition: "supported",
    answer: SUPPORTED_ANSWER,
    source_refs: sourceRefs,
    reason_set: ["supported"],
    recorded_cost: 0,
    elapsed_ms: 12,
    performance_miss: false,
  };
}

export async function readQuestion(questionId: string): Promise<ReadResponse> {
  roleHeader();
  await wait();
  if (consumeFailure("read")) {
    throw new Error("read-failed");
  }
  const row = questions.get(questionId);
  if (!row) {
    return { found: false, question_id: questionId };
  }
  if (row.disposition === "technical_issue") {
    return {
      found: true,
      question_id: questionId,
      disposition: "technical_issue",
      failure_identity: "technical_failure",
    };
  }
  if (row.disposition === "waiting" && !row.approved) {
    return {
      found: true,
      question_id: questionId,
      disposition: "waiting",
      reason_set: ["customer-specific loan information"],
    };
  }
  return {
    found: true,
    question_id: questionId,
    disposition: "supported",
    answer: row.draft ?? "",
    source_refs: row.sourceRefs,
    reason_set: ["supported"],
  };
}

export async function openApprovalItem(questionId: string): Promise<OpenResponse> {
  roleHeader();
  await wait();
  if (consumeFailure("open")) {
    throw new Error("open-failed");
  }
  const row = questions.get(questionId);
  if (!row || row.disposition !== "waiting" || row.approved) {
    return { found: false, question_id: questionId };
  }
  return {
    found: true,
    question_id: questionId,
    question: row.question,
    draft: row.draft ?? "",
    source_refs: row.sourceRefs,
  };
}

export async function replaceDraft(questionId: string, replacement: string): Promise<ReplaceResponse> {
  roleHeader();
  await wait();
  const text = replacement.trim();
  if (!text) {
    return { ok: false, reason: "empty" };
  }
  if (consumeFailure("replace")) {
    throw new Error("save-failed");
  }
  const row = questions.get(questionId);
  if (!row || row.approved || row.disposition !== "waiting") {
    return { ok: false, reason: "rejected" };
  }
  row.draft = text;
  row.replacementStored = true;
  persist();
  return { ok: true, draft: row.draft, source_refs: row.sourceRefs };
}

export async function recordApproval(questionId: string): Promise<ApprovalResponse> {
  roleHeader();
  await wait();
  if (consumeFailure("approve")) {
    throw new Error("send-failed");
  }
  const row = questions.get(questionId);
  if (!row || row.approved || row.disposition !== "waiting") {
    return { ok: false, reason: "rejected" };
  }
  row.approved = true;
  persist();
  return { ok: true, draft: row.draft ?? "", source_refs: row.sourceRefs };
}
