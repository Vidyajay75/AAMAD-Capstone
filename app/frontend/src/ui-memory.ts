import type { CustomerView } from "./api/types";

const VISIBLE_KEY = "mscs-visible-result";

type Stored = { questionId: string; view: CustomerView };

export function loadVisibleResult(questionId: string): CustomerView | null {
  try {
    const raw = sessionStorage.getItem(VISIBLE_KEY);
    if (!raw) {
      return null;
    }
    const stored = JSON.parse(raw) as Stored;
    if (stored.questionId !== questionId || !stored.view || typeof stored.view !== "object") {
      return null;
    }
    return stored.view;
  } catch {
    return null;
  }
}

export function saveVisibleResult(questionId: string, view: CustomerView) {
  const payload: Stored = { questionId, view };
  sessionStorage.setItem(VISIBLE_KEY, JSON.stringify(payload));
}

export type SentSnapshot = {
  questionId: string;
  question: string;
  draft: string;
  sourceRefs: string[];
};

const SENT_KEY = "mscs-sent";

export function loadSent(questionId: string): SentSnapshot | null {
  try {
    const raw = sessionStorage.getItem(SENT_KEY);
    if (!raw) {
      return null;
    }
    const stored = JSON.parse(raw) as SentSnapshot;
    if (stored.questionId !== questionId || typeof stored.draft !== "string") {
      return null;
    }
    return stored;
  } catch {
    return null;
  }
}

export function saveSent(snapshot: SentSnapshot) {
  sessionStorage.setItem(SENT_KEY, JSON.stringify(snapshot));
}

const SAVED_KEY = "mscs-replacement-saved";

export function markReplacementSaved(questionId: string) {
  const ids = readSavedIds();
  ids.add(questionId);
  sessionStorage.setItem(SAVED_KEY, JSON.stringify([...ids]));
}

export function wasReplacementSaved(questionId: string) {
  return readSavedIds().has(questionId);
}

function readSavedIds() {
  try {
    const raw = sessionStorage.getItem(SAVED_KEY);
    const ids = raw ? (JSON.parse(raw) as string[]) : [];
    return new Set(ids);
  } catch {
    return new Set<string>();
  }
}

export function clearUiMemory() {
  sessionStorage.removeItem(VISIBLE_KEY);
  sessionStorage.removeItem(SENT_KEY);
  sessionStorage.removeItem(SAVED_KEY);
}
