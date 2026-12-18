"use client";

import { useEffect, useId, useRef, useState } from "react";
import { OWN_KEY_STORAGE } from "@/lib/api";

interface Props {
  open: boolean;
  onClose: () => void;
}

/**
 * The visitor's own Gemini key. Kept in sessionStorage so it disappears when
 * the tab closes, and sent as a header on their own requests only.
 */
export function OwnKeyDialog({ open, onClose }: Props) {
  const inputId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const [value, setValue] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!open) return;
    try {
      setValue(window.sessionStorage.getItem(OWN_KEY_STORAGE) ?? "");
    } catch {
      setValue("");
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    dialogRef.current?.querySelector("input")?.focus();
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const save = () => {
    try {
      const trimmed = value.trim();
      if (trimmed) {
        window.sessionStorage.setItem(OWN_KEY_STORAGE, trimmed);
      } else {
        window.sessionStorage.removeItem(OWN_KEY_STORAGE);
      }
      setSaved(true);
      window.setTimeout(onClose, 700);
    } catch {
      setSaved(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-[var(--bg)]/80 p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby={`${inputId}-title`}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        className="card w-full max-w-md p-6"
      >
        <h2 id={`${inputId}-title`} className="text-[19px]">
          Use your own Gemini key
        </h2>
        <p className="mt-2 text-[14px] leading-relaxed text-[var(--muted)]">
          Your key stays in this browser tab, is sent only with your own
          interview, and is never saved on our server. It lifts the two-a-day
          limit.
        </p>

        <label
          htmlFor={inputId}
          className="mt-5 block text-[13px] font-medium"
        >
          Gemini API key
        </label>
        <input
          id={inputId}
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Paste your key"
          className="field code-box mt-2 w-full px-3.5 py-2.5 text-[13px] focus:outline-none"
        />

        <p className="mt-2 text-[12.5px] text-[var(--muted)]">
          Get one free at{" "}
          <a
            href="https://aistudio.google.com/apikey"
            target="_blank"
            rel="noreferrer noopener"
            className="underline underline-offset-4"
          >
            Google AI Studio
          </a>
          .
        </p>

        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className="btn btn-ghost px-4 py-2.5"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={save}
            className="btn btn-primary px-4 py-2.5"
          >
            {saved ? "Saved" : "Save key"}
          </button>
        </div>
      </div>
    </div>
  );
}
