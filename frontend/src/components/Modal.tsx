import { useEffect } from "react";
import { X } from "lucide-react";

/**
 * Accessible modal dialog used for decisions that need a written reason
 * (policy overrides, rejections). Closes on Escape, backdrop click and the
 * close button, and locks page scrolling while open.
 */
export function Modal({
  open,
  title,
  description,
  onClose,
  children,
  footer,
  icon,
  tone = "default",
}: {
  open: boolean;
  title: string;
  description?: React.ReactNode;
  onClose: () => void;
  children: React.ReactNode;
  footer?: React.ReactNode;
  icon?: React.ReactNode;
  tone?: "default" | "amber" | "red";
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [open, onClose]);

  if (!open) return null;

  const toneClass =
    tone === "amber"
      ? "bg-amber-50 text-amber-600"
      : tone === "red"
        ? "bg-red-50 text-red-600"
        : "bg-indigo-50 text-indigo-600";

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-gray-900/50 sm:items-center sm:p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="max-h-[90vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:max-w-lg sm:rounded-xl"
      >
        <div className="flex items-start gap-3">
          {icon && (
            <span className={`mt-0.5 rounded-lg p-2 ${toneClass}`}>{icon}</span>
          )}
          <div className="min-w-0 flex-1">
            <h2 className="text-base font-semibold text-gray-900">{title}</h2>
            {description && (
              <div className="mt-1 text-sm leading-relaxed text-gray-500">
                {description}
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4">{children}</div>

        {footer && (
          <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
