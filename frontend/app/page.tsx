"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, startInterview } from "@/lib/api";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { RepoInput } from "@/components/RepoInput";
import { OwnKeyDialog } from "@/components/OwnKeyDialog";
import { LandingExample } from "@/components/LandingExample";
import { LoadingSteps } from "@/components/LoadingSteps";
import { Reveal } from "@/components/Reveal";

export default function LandingPage() {
  const router = useRouter();
  const [repoUrl, setRepoUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [practice, setPractice] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [keyOpen, setKeyOpen] = useState(false);

  const start = useCallback(
    async (link: string, asPractice: boolean) => {
      setBusy(true);
      setPractice(asPractice);
      setError(null);
      try {
        const interview = await startInterview(link, asPractice);
        router.push(`/interview/${interview.id}`);
      } catch (caught) {
        setError(
          caught instanceof ApiError
            ? caught.message
            : "Something went wrong. Please try again.",
        );
        setBusy(false);
      }
    },
    [router],
  );

  if (busy) {
    return <LoadingSteps practice={practice} />;
  }

  return (
    <main className="min-h-dvh">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-6 py-5">
        <Logo />
        <ThemeToggle />
      </header>

      <section className="mx-auto flex w-full max-w-2xl flex-col items-center px-6 pb-24 pt-[8vh] text-center sm:pt-[13vh]">
        <span className="badge enter enter-1">
          Ten questions about <b>your own lines</b>
          <span
            aria-hidden="true"
            className="ml-1 grid h-[22px] w-[22px] place-items-center rounded-full"
            style={{ background: "var(--bg)" }}
          >
            <svg viewBox="0 0 11 11" className="h-[11px] w-[11px]" fill="none">
              <path
                d="M2 9 9 2M4 2h5v5"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </span>
        </span>

        <h1 className="mt-5 text-[clamp(38px,6.6vw,64px)]">
          <Reveal text="Can you explain" delay={120} />
          <br />
          <Reveal text="your own code?" delay={120 + 3 * 55} />
        </h1>

        <p className="enter enter-3 mt-[18px] max-w-[36em] text-[17.5px] leading-[1.55] text-[var(--muted)]">
          Paste your GitHub repo and get ten interview questions about the lines
          you wrote — then a mark out of ten on every answer.
        </p>

        <div className="enter enter-4 mt-8 w-full">
          <RepoInput
            onStart={start}
            busy={busy}
            value={repoUrl}
            onValueChange={setRepoUrl}
          />
        </div>

        {error ? (
          <p
            role="alert"
            className="card mt-4 px-4 py-3 text-[14px] leading-relaxed"
            style={{ borderColor: "var(--low)" }}
          >
            {error}
          </p>
        ) : null}

        <div className="enter enter-4 mt-5 flex flex-wrap items-center justify-center gap-x-5 gap-y-2">
          <button
            type="button"
            onClick={() => setKeyOpen(true)}
            className="text-[13.5px] text-[var(--muted)] underline decoration-[var(--line-strong)] underline-offset-4 transition-colors hover:text-[var(--text)]"
          >
            Use my own Gemini key
          </button>
          <button
            type="button"
            onClick={() => {
              const repo = repoUrl.trim();
              if (repo) {
                void start(repo, true);
                return;
              }
              setError(
                "Paste your repository link first, then choose to practise without AI.",
              );
              document
                .querySelector<HTMLInputElement>('input[inputmode="url"]')
                ?.focus();
            }}
            className="text-[13.5px] text-[var(--muted)] underline decoration-[var(--line-strong)] underline-offset-4 transition-colors hover:text-[var(--text)]"
          >
            Practise without AI
          </button>
        </div>

        <ol className="enter enter-4 mt-14 grid w-full gap-5 border-t border-[var(--line)] pt-8 text-left sm:grid-cols-3">
          {[
            ["Your code is parsed", "A parser, not a model, picks the ten functions that carry the most weight."],
            ["You are questioned", "Each question names real lines, not general theory."],
            ["You are marked", "A score out of ten, what you missed, and a strong answer."],
          ].map(([title, body], index) => (
            <li key={title}>
              <span className="code-box text-[11.5px] text-[var(--muted)]">
                0{index + 1}
              </span>
              <p className="mt-1.5 text-[14.5px] font-medium">{title}</p>
              <p className="mt-1 text-[13.5px] leading-relaxed text-[var(--muted)]">
                {body}
              </p>
            </li>
          ))}
        </ol>
      </section>

      <LandingExample />

      <footer className="mx-auto w-full max-w-5xl px-6 pb-10">
        <p className="border-t border-[var(--line)] pt-6 text-[13px] text-[var(--muted)]">
          Public repositories only. Nothing you paste is stored or run.
        </p>
      </footer>

      <OwnKeyDialog open={keyOpen} onClose={() => setKeyOpen(false)} />
    </main>
  );
}
