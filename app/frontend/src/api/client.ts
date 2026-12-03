/**
 * Workflow API client. Paths are relative. The Vite dev server proxies
 * `/questions` to the local API. Every call sends `X-Role`.
 */
import { roleHeader } from "../role";
import type {
  ApprovalResponse,
  OpenResponse,
  ReadResponse,
  ReplaceResponse,
  SubmitResponse,
} from "./types";

function questionPath(questionId: string, suffix = ""): string {
  return `/questions/${encodeURIComponent(questionId)}${suffix}`;
}

async function callApi(path: string, init?: RequestInit): Promise<unknown> {
  const headers = new Headers(init?.headers);
  headers.set("X-Role", roleHeader()["X-Role"]);
  if (init?.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(path, { ...init, headers });
  } catch {
    throw new Error("no-response");
  }
  if (!response.ok) {
    throw new Error(`http-${response.status}`);
  }
  try {
    return await response.json();
  } catch {
    throw new Error("no-response");
  }
}

export function submitQuestion(question: string): Promise<SubmitResponse> {
  return callApi("/questions", {
    method: "POST",
    body: JSON.stringify({ question }),
  }) as Promise<SubmitResponse>;
}

export function readQuestion(questionId: string): Promise<ReadResponse> {
  return callApi(questionPath(questionId)) as Promise<ReadResponse>;
}

export function openApprovalItem(questionId: string): Promise<OpenResponse> {
  return callApi(questionPath(questionId, "/approval")) as Promise<OpenResponse>;
}

export function replaceDraft(
  questionId: string,
  replacement: string,
): Promise<ReplaceResponse> {
  return callApi(questionPath(questionId, "/draft"), {
    method: "PUT",
    body: JSON.stringify({ replacement }),
  }) as Promise<ReplaceResponse>;
}

export function recordApproval(questionId: string): Promise<ApprovalResponse> {
  return callApi(questionPath(questionId, "/approval"), {
    method: "POST",
  }) as Promise<ApprovalResponse>;
}
