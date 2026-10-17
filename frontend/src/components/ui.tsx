import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, X } from "lucide-react";

/* ---------- Toasts ---------- */

export type ToastKind = "success" | "error";

export interface ToastItem {
  id: number;
  kind: ToastKind;
  text: string;
}

let toastSeq = 0;

/** Lightweight local toast queue. Success toasts auto-dismiss; errors stay until closed. */
export function useToasts() {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timers = useRef(new Map<number, number>());

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
    const handle = timers.current.get(id);
    if (handle) {
      window.clearTimeout(handle);
      timers.current.delete(id);
    }
  }, []);

  const push = useCallback(
    (kind: ToastKind, text: string) => {
      const id = ++toastSeq;
      setToasts((prev) => [...prev.slice(-3), { id, kind, text }]);
      if (kind === "success") {
        timers.current.set(
          id,
          window.setTimeout(() => dismiss(id), 3500)
        );
      }
    },
    [dismiss]
  );

  useEffect(() => {
    const map = timers.current;
    return () => {
      map.forEach((h) => window.clearTimeout(h));
      map.clear();
    };
  }, []);

  return { toasts, push, dismiss };
}

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[];
  onDismiss: (id: number) => void;
}) {
  if (toasts.length === 0) return null;
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.kind}`}>
          {t.kind === "success" ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
          <div className="toast-body">{t.text}</div>
          <button
            type="button"
            className="toast-close"
            onClick={() => onDismiss(t.id)}
            aria-label="Dismiss"
          >
            <X size={13} />
          </button>
        </div>
      ))}
    </div>
  );
}

/* ---------- Empty state ---------- */

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      {icon}
      <strong>{title}</strong>
      {children && <p>{children}</p>}
      {action && <div style={{ marginTop: 10 }}>{action}</div>}
    </div>
  );
}

/* ---------- Inline error banner ---------- */

export function ErrorBanner({ message, onClose }: { message: string; onClose?: () => void }) {
  return (
    <div className="banner banner-error" role="alert">
      <AlertCircle size={15} />
      <div className="banner-body">{message}</div>
      {onClose && (
        <button type="button" className="toast-close" onClick={onClose} aria-label="Dismiss">
          <X size={13} />
        </button>
      )}
    </div>
  );
}

/* ---------- Helpers ---------- */

export function errorText(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return "";
  const s = value.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function runStatusTone(status: string): "green" | "red" | "amber" | "blue" {
  if (status === "completed") return "green";
  if (status === "failed") return "red";
  if (status === "completed_with_errors" || status === "cancelled") return "amber";
  return "blue";
}

export function scoreTone(score: number): "green" | "blue" | "amber" | "red" {
  if (score >= 80) return "green";
  if (score >= 65) return "blue";
  if (score >= 45) return "amber";
  return "red";
}

/** Close an overlay on Escape and lock body scroll while it is open. */
export function useOverlay(open: boolean, onClose: () => void) {
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeRef.current();
    };
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prevOverflow;
    };
  }, [open]);
}
