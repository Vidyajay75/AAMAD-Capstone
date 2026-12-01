import type { ReactNode } from "react";
import { navigate } from "../handoff";

export function PageShell({
  roleLabel,
  wide = false,
  children,
}: {
  roleLabel: string;
  wide?: boolean;
  children: ReactNode;
}) {
  return (
    <>
      <header className={wide ? "page-header page-header-wide" : "page-header"}>
        <p className="role-label">{roleLabel}</p>
      </header>
      <main className={wide ? "page-main page-main-wide" : "page-main"}>{children}</main>
    </>
  );
}

export function Button({
  children,
  variant = "primary",
  type = "button",
  disabled = false,
  onClick,
}: {
  children: string;
  variant?: "primary" | "secondary";
  type?: "button" | "submit";
  disabled?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type={type}
      className={variant === "secondary" ? "btn-secondary" : "btn-primary"}
      disabled={disabled}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

export function TextLink({ href, children }: { href: string; children: string }) {
  return (
    <a
      href={href}
      onClick={(event) => {
        if (
          event.defaultPrevented ||
          event.button !== 0 ||
          event.metaKey ||
          event.ctrlKey ||
          event.shiftKey ||
          event.altKey
        ) {
          return;
        }
        event.preventDefault();
        navigate(href);
      }}
    >
      {children}
    </a>
  );
}

export function StatusBanner({
  tone,
  children,
}: {
  tone: "wait" | "sent" | "danger";
  children: string;
}) {
  return (
    <p className={`status status-${tone}`} role="status">
      {children}
    </p>
  );
}

export function FieldError({ id, children }: { id: string; children: string }) {
  return (
    <p id={id} className="field-error" role="alert">
      {children}
    </p>
  );
}

export function SourceList({ ids }: { ids: string[] }) {
  return (
    <section aria-label="Sources">
      <h2>Sources</h2>
      {ids.length === 0 ? (
        <p className="sources-none">None.</p>
      ) : (
        <ul className="sources">
          {ids.map((id, index) => (
            <li key={`${id}-${index}`}>{id}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function Checking({ children }: { children: string }) {
  return (
    <p className="checking" role="status">
      {children}
    </p>
  );
}
