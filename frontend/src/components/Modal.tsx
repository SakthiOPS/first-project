import { ReactNode, useEffect } from "react";

export default function Modal({ title, onClose, children, wide = false }: {
  title: string; onClose: () => void; children: ReactNode; wide?: boolean;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center overflow-auto bg-nisha-ink/65 p-0 backdrop-blur-sm sm:items-start sm:p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className={`animate-pop w-full rounded-t-3xl bg-white p-4 shadow-2xl ring-1 ring-black/5 sm:mt-8 sm:rounded-2xl sm:p-5 ${wide ? "sm:max-w-3xl" : "sm:max-w-lg"} max-h-[94dvh] overflow-auto`}>
        <div className="color-strip -mx-4 -mt-4 mb-4 !h-1 sm:-mx-5 sm:-mt-5" />
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-nisha-ink">{title}</h2>
          <button
            className="btn btn-secondary h-9 min-h-0 w-9 rounded-full p-0 hover:rotate-90 hover:border-nisha-orange hover:bg-nisha-orange hover:text-nisha-ink"
            onClick={onClose}
            aria-label="Close"
          >✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}