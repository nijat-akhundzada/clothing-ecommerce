"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";

export function Drawer({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal();
  }, []);
  return (
    <dialog className="drawer" ref={ref} aria-labelledby={titleId} onClose={onClose}>
      <div className="drawer-inner">
        <div className="drawer-title">
          <h2 id={titleId}>{title}</h2>
          <button className="quiet-button" type="button" onClick={() => ref.current?.close()} aria-label={`Close ${title.toLowerCase()}`}>×</button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
