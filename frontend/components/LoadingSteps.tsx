"use client";

import { useEffect, useState } from "react";
import { Logo } from "@/components/Logo";

const BLURRED_CODE = `async def create_booking(room_id: int, guest: str):
    beds = count_free_beds(room_id)
    if beds <= 0:
        raise HTTPException(status_code=409)
    record = {"room": room_id, "guest": guest}
    try:
        save_booking(record)
    except ValueError:
        raise HTTPException(status_code=400)
    return record`;

/**
 * The steps the server really works through, in order. There is no percentage,
 * because the server cannot tell us one honestly.
 */
const STEPS = [
  { label: "Reading your repository", after: 0 },
  { label: "Choosing the functions that matter", after: 4500 },
  { label: "Writing your questions", after: 11000 },
] as const;

export function LoadingSteps({ practice }: { practice: boolean }) {
  const [reached, setReached] = useState(0);

  useEffect(() => {
    // These mark which step the server is most likely on. The last step stays
    // lit until the request actually returns.
    const timers = STEPS.map((step, index) =>
      step.after === 0
        ? null
        : window.setTimeout(() => setReached((r) => Math.max(r, index)), step.after),
    );
    return () => {
      for (const timer of timers) if (timer !== null) window.clearTimeout(timer);
    };
  }, []);

  const steps = practice
    ? [STEPS[0], STEPS[1], { label: "Building your questions", after: 11000 }]
    : STEPS;

  return (
    <main className="min-h-dvh">
      <header className="mx-auto flex w-full max-w-5xl items-center px-6 py-5">
        <Logo />
      </header>

      <section className="mx-auto flex w-full max-w-xl flex-col px-6 pt-[12vh]">
        <h1 className="text-[clamp(1.5rem,3.6vw,2rem)]">Reading your code</h1>

        <ol className="mt-7 space-y-3">
          {steps.map((step, index) => {
            const done = index < reached;
            const active = index === reached;
            return (
              <li
                key={step.label}
                className="flex items-center gap-3 text-[14.5px]"
                aria-current={active ? "step" : undefined}
              >
                <span
                  aria-hidden="true"
                  className={`grid h-[18px] w-[18px] shrink-0 place-items-center rounded-full border ${
                    active ? "pulse-dot" : ""
                  }`}
                  style={{
                    borderColor:
                      done || active ? "var(--accent)" : "var(--line-strong)",
                    background: done ? "var(--accent)" : "transparent",
                  }}
                >
                  {done ? (
                    <svg
                      viewBox="0 0 12 12"
                      className="h-3 w-3"
                      fill="none"
                      stroke="var(--accent-contrast)"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="m2.6 6.2 2.2 2.2 4.6-4.8" />
                    </svg>
                  ) : null}
                </span>
                <span
                  className={
                    done || active ? "text-[var(--text)]" : "text-[var(--muted)]"
                  }
                >
                  {step.label}
                  {active ? <span className="sr-only"> — in progress</span> : null}
                </span>
              </li>
            );
          })}
        </ol>

        {/* A soft line of light sweeps down a blurred block of code. */}
        <div
          aria-hidden="true"
          className="sweep card relative mt-9 overflow-hidden p-5"
        >
          <pre className="code-box m-0 select-none text-[12.5px] text-[var(--muted)] blur-[3px]">
            <code>{BLURRED_CODE}</code>
          </pre>
        </div>

        <p className="mt-5 text-[13.5px] leading-relaxed text-[var(--muted)]">
          The first visit to a repository can take up to a minute. Later
          interviews on the same commit are much quicker.
        </p>
      </section>
    </main>
  );
}
