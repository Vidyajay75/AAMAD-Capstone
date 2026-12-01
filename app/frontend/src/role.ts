export type Role = "customer" | "representative";

const ROLE_KEY = "role";

export function readRole(): Role {
  try {
    return sessionStorage.getItem(ROLE_KEY) === "representative" ? "representative" : "customer";
  } catch {
    return "customer";
  }
}

export function roleHeader(): { "X-Role": Role } {
  return { "X-Role": readRole() };
}

export function roleLabel(role: Role): string {
  return role === "representative" ? "Support representative" : "Mortgage customer";
}
