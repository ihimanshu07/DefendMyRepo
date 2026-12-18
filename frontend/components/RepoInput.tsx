"use client";

import { useId } from "react";

interface Props {
  onStart: (repoUrl: string, practice: boolean) => void;
  busy: boolean;
  /** Held by the page, so a failed attempt never clears what was typed. */
  value: string;
  onValueChange: (value: string) => void;
}

export function RepoInput({ onStart, busy, value, onValueChange }: Props) {
  const inputId = useId();
  const hintId = useId();

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = value.trim();
    if (trimmed && !busy) onStart(trimmed, false);
  };

  return (
    <form onSubmit={submit} className="w-full">
      <label htmlFor={inputId} className="sr-only">
        Your public GitHub repository link
      </label>

      <div className="field flex flex-col gap-1.5 p-1.5 sm:h-[54px] sm:flex-row sm:items-center">
        <span
          aria-hidden="true"
          className="hidden shrink-0 pl-3 text-[var(--muted)] sm:block"
        >
          <svg viewBox="0 0 16 16" className="h-4 w-4" fill="currentColor">
            <path d="M8 .2a8 8 0 0 0-2.5 15.6c.4.07.55-.17.55-.38v-1.3C3.83 14.6 3.35 13 3.35 13c-.37-.95-.9-1.2-.9-1.2-.74-.5.06-.5.06-.5.82.06 1.25.84 1.25.84.73 1.25 1.9.89 2.37.68.07-.53.28-.89.52-1.1-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.03 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.14.46.55.38A8 8 0 0 0 8 .2Z" />
          </svg>
        </span>

        <input
          id={inputId}
          type="text"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={value}
          onChange={(event) => onValueChange(event.target.value)}
          placeholder="github.com/your-name/your-project"
          aria-describedby={hintId}
          disabled={busy}
          className="input code-box min-w-0 flex-1 px-3 py-2.5 text-[13px] focus:outline-none disabled:opacity-60 sm:py-0"
        />

        <button
          type="submit"
          disabled={busy || value.trim().length === 0}
          className="btn btn-primary h-[42px] shrink-0 px-5"
        >
          {busy ? "Reading…" : "Start interview"}
        </button>
      </div>

      <p id={hintId} className="mx-auto mt-3 max-w-[44em] text-[13.5px] text-[var(--muted)]">
        Public repositories: Python, JavaScript, TypeScript, Go, Java, Rust and eight
        more. Your code is read in memory and never stored.
      </p>
    </form>
  );
}
