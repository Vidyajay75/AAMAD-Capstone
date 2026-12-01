export type Disposition = "supported" | "waiting" | "technical_issue";

export type SubmitResponse = {
  question_id: string;
  disposition: Disposition;
  answer?: string;
  source_refs?: string[];
  reason_set?: string[];
  recorded_cost?: number;
  elapsed_ms?: number;
  performance_miss?: boolean;
  failure_identity?: string;
};

export type ReadResponse =
  | (SubmitResponse & { found: true })
  | { found: false; question_id: string };

export type OpenResponse =
  | {
      found: true;
      question_id: string;
      question: string;
      draft: string;
      source_refs: string[];
    }
  | { found: false; question_id: string };

export type ReplaceResponse =
  | { ok: true; draft: string; source_refs: string[] }
  | { ok: false; reason: string };

export type ApprovalResponse =
  | { ok: true; draft: string; source_refs: string[] }
  | { ok: false; reason: string };

export type CustomerView =
  | { kind: "unknown" }
  | { kind: "technical_issue" }
  | { kind: "waiting" }
  | { kind: "supported"; answer: string; sourceRefs: string[] };

export function toCustomerView(body: {
  found?: boolean;
  disposition?: string;
  answer?: string;
  source_refs?: string[];
}): CustomerView | null {
  if (body.found === false) {
    return { kind: "unknown" };
  }
  if (body.disposition === "technical_issue") {
    return { kind: "technical_issue" };
  }
  if (body.disposition === "waiting") {
    return { kind: "waiting" };
  }
  if (body.disposition === "supported") {
    return {
      kind: "supported",
      answer: body.answer ?? "",
      sourceRefs: Array.isArray(body.source_refs) ? body.source_refs.map(String) : [],
    };
  }
  return null;
}
