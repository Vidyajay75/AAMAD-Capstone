import type { OpenResponse, SubmitResponse } from "./api/types";

let resultSeed: { questionId: string; body: SubmitResponse } | null = null;
let itemSeed: { questionId: string; body: OpenResponse } | null = null;

export function seedResult(questionId: string, body: SubmitResponse) {
  resultSeed = { questionId, body };
}

export function readResultSeed(questionId: string): SubmitResponse | null {
  if (resultSeed?.questionId === questionId) {
    return resultSeed.body;
  }
  return null;
}

export function seedItem(questionId: string, body: OpenResponse) {
  itemSeed = { questionId, body };
}

export function readItemSeed(questionId: string): OpenResponse | null {
  if (itemSeed?.questionId === questionId) {
    return itemSeed.body;
  }
  return null;
}

export function clearSeeds() {
  resultSeed = null;
  itemSeed = null;
}

export function navigate(path: string) {
  history.pushState(null, "", path);
  window.dispatchEvent(new Event("mscs-navigate"));
}

export function replace(path: string) {
  history.replaceState(null, "", path);
  window.dispatchEvent(new Event("mscs-navigate"));
}
