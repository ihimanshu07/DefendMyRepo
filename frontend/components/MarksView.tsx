"use client";

import { useState } from "react";
import type { Interview, InterviewResult, Topic } from "@/lib/api";
import { ScoreRing } from "@/components/ScoreRing";
import { StudyTopics } from "@/components/StudyTopics";

const KIND_LABEL: Record<string, string> = {
  design: "Design",
  trace: "Trace",
  edge_case: "Edge case",
  change: "Change",
  debugging: "Debugging",
};

function toneFor(percent: number): "high" | "mid" | "low" {
  if (percent >= 70) return "high";
  if (percent >= 40) return "mid";
  return "low";
}

export function MarksView({
  interview,
  result,
  topics,
}: {
  interview: Interview;
  result: InterviewResult;
  topics: Topic[];
}) {
  const [copied, setCopied] = useState(false);
  const [warned, setWarned] = useState(false);

  const aiMarked = result.ai_marked;
  const total = result.total ?? 0;
  const outOf = result.out_of ?? result.items.length * 10;
  const percent = result.percent ?? (outOf > 0 ? Math.round((total / outOf) * 100) : 0);
  const tone = toneFor(percent);

  const share = async () => {
    if (!warned) {
      setWarned(true);
      return;
    }
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2600);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-6 pb-24">
      <header className="flex flex-col gap-7 sm:flex-row sm:items-center sm:gap-9">
        {aiMarked ? (
          <ScoreRing score={total} outOf={outOf} tone={tone} />
        ) : (
          <div className="card shrink-0 px-6 py-5 text-center">
            <div className="text-[34px] font-semibold leading-none tracking-[-0.04em] tabular-nums">
              {result.answered ?? 0}
              <span className="text-[var(--muted)]">
                /{result.of ?? result.items.length}
              </span>
            </div>
            <div className="mt-1.5 text-[12px] text-[var(--muted)]">answered</div>
          </div>
        )}

        <div className="min-w-0">
          <h1 className="text-[clamp(1.6rem,3.6vw,2.1rem)]">
            {aiMarked ? "Your marks" : "Your practice run"}
          </h1>
          <p className="mt-2.5 max-w-[58ch] text-[14.5px] leading-relaxed text-[var(--muted)]">
            {result.summary}
          </p>
          {!aiMarked ? (
            <span className="badge mt-3">Not marked by AI</span>
          ) : null}
        </div>
      </header>

      <section aria-labelledby="answers-heading" className="mt-12">
        <h2 id="answers-heading" className="text-[17px]">
          Every question
        </h2>

        <ul className="mt-4 divide-y divide-[var(--line)] border-y border-[var(--line)]">
          {result.items.map((item, index) => (
            <li key={item.index}>
              <details className="group">
                <summary className="flex cursor-pointer list-none items-start gap-3.5 py-3.5">
                  <span className="code-box mt-[3px] w-5 shrink-0 text-[11.5px] text-[var(--muted)]">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[14.5px] leading-snug">
                      {item.question}
                    </span>
                    {item.kind ? (
                      <span className="mt-1 block text-[12.5px] text-[var(--muted)]">
                        {KIND_LABEL[item.kind] ?? item.kind}
                      </span>
                    ) : null}
                  </span>
                  <span className="shrink-0 text-right">
                    {aiMarked ? (
                      <span
                        className="text-[14px] font-semibold tabular-nums"
                        style={{
                          color:
                            (item.score ?? 0) >= 7
                              ? "var(--high)"
                              : (item.score ?? 0) >= 4
                                ? "var(--mid)"
                                : "var(--low)",
                        }}
                      >
                        {item.score}
                        <span className="text-[var(--muted)]">/10</span>
                      </span>
                    ) : (
                      <span className="text-[12.5px] text-[var(--muted)]">
                        {item.answered ? "Answered" : "Blank"}
                      </span>
                    )}
                  </span>
                  <svg
                    viewBox="0 0 16 16"
                    aria-hidden="true"
                    className="mt-1.5 h-3.5 w-3.5 shrink-0 text-[var(--muted)] transition-transform group-open:rotate-180"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="m3.5 6 4.5 4.5L12.5 6" />
                  </svg>
                </summary>

                <div className="space-y-4 pb-6 pl-[2.1rem] text-[14.5px] leading-relaxed">
                  <div>
                    <p className="text-[12.5px] font-medium text-[var(--muted)]">
                      Your answer
                    </p>
                    <p className="mt-1 whitespace-pre-wrap">
                      {item.answer.trim() === "" ? (
                        <span className="text-[var(--muted)]">
                          You left this one blank.
                        </span>
                      ) : (
                        item.answer
                      )}
                    </p>
                  </div>

                  {aiMarked ? (
                    <>
                      {item.good ? (
                        <div>
                          <p className="text-[12.5px] font-medium text-[var(--muted)]">
                            What was good
                          </p>
                          <p className="mt-1">{item.good}</p>
                        </div>
                      ) : null}
                      {item.missing ? (
                        <div>
                          <p className="text-[12.5px] font-medium text-[var(--muted)]">
                            What was missing
                          </p>
                          <p className="mt-1">{item.missing}</p>
                        </div>
                      ) : null}
                      {item.model_answer ? (
                        <div className="card bg-[var(--surface)] p-4">
                          <p className="text-[12.5px] font-medium text-[var(--muted)]">
                            A strong answer
                          </p>
                          <p className="mt-1">{item.model_answer}</p>
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <div className="card bg-[var(--surface)] p-4">
                      <p className="text-[12.5px] font-medium text-[var(--muted)]">
                        Points a good answer covers
                      </p>
                      <ul className="mt-2 space-y-1.5">
                        {(item.checklist ?? []).map((point) => (
                          <li key={point} className="flex gap-2.5">
                            <span
                              aria-hidden="true"
                              className="mt-[9px] h-1 w-1 shrink-0 rounded-full"
                              style={{ background: "var(--accent)" }}
                            />
                            <span>{point}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </details>
            </li>
          ))}
        </ul>
      </section>

      {result.study_next && result.study_next.length > 0 ? (
        <section aria-labelledby="weak-heading" className="mt-12">
          <h2 id="weak-heading" className="text-[17px]">
            Where you lost marks
          </h2>
          <ul className="mt-4 flex flex-wrap gap-2">
            {result.study_next.map((topic) => (
              <li key={topic} className="badge !text-[var(--text)] px-3 py-1">
                {topic}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <div className="mt-12">
        <StudyTopics topics={topics} />
      </div>

      <section className="mt-12 border-t border-[var(--line)] pt-7">
        {warned && !copied ? (
          <p className="mb-4 max-w-[52ch] text-[13.5px] leading-relaxed text-[var(--muted)]">
            Anyone with this link can read your answers and your marks. Press
            again to copy it.
          </p>
        ) : null}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => void share()}
            className="btn btn-secondary px-4 py-2.5"
          >
            {copied ? "Link copied" : warned ? "Copy the link anyway" : "Share my marks"}
          </button>
          <a href="/" className="btn btn-ghost px-4 py-2.5">
            Interview another repository
          </a>
        </div>
        <p className="code-box mt-5 text-[12px] text-[var(--muted)]">
          {interview.repo} @ {interview.sha.slice(0, 7)}
        </p>
      </section>
    </div>
  );
}
