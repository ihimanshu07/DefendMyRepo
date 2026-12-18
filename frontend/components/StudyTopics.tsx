import type { Topic } from "@/lib/api";

/**
 * What to revise before the real interview. Topics come from the libraries
 * this repository imports and from what the analyzer found in it, so the list
 * is about this project.
 *
 * The video links are YouTube searches rather than one chosen video: a search
 * cannot rot, and we do not claim a video exists that nobody has watched.
 */
export function StudyTopics({ topics }: { topics: Topic[] }) {
  if (topics.length === 0) return null;

  return (
    <section aria-labelledby="study-heading">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="study-heading" className="text-[17px]">
          Revise before the real thing
        </h2>
        <span className="text-[12.5px] text-[var(--muted)]">
          {topics.length} topics from your code
        </span>
      </div>

      <ul className="mt-4 grid items-stretch gap-2.5 sm:grid-cols-2">
        {topics.map((topic) => (
          <li key={topic.name} className="card flex h-full flex-col p-4">
            <h3 className="text-[14.5px] font-medium leading-snug">
              {topic.name}
            </h3>
            <p className="mt-1.5 text-[13.5px] leading-relaxed text-[var(--muted)]">
              {topic.why}
            </p>
            <div className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-1.5 pt-4">
              <a
                href={topic.docs_url}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[var(--text)] underline decoration-[var(--line-strong)] underline-offset-4 transition-colors hover:decoration-[var(--accent)]"
              >
                <svg
                  viewBox="0 0 16 16"
                  className="h-3.5 w-3.5 shrink-0"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M3 2.6h6.2L13 6.4V13.4H3Z" />
                  <path d="M9 2.6v4h4" />
                </svg>
                {topic.docs_label}
              </a>
              <a
                href={topic.watch_url}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-1.5 text-[13px] text-[var(--muted)] underline decoration-[var(--line)] underline-offset-4 transition-colors hover:text-[var(--text)]"
              >
                <svg
                  viewBox="0 0 16 16"
                  className="h-3.5 w-3.5 shrink-0"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.4"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <rect x="2" y="3.4" width="12" height="9.2" rx="2.4" />
                  <path d="m6.9 6.6 3 1.8-3 1.8Z" fill="currentColor" />
                </svg>
                Find a video
              </a>
            </div>
          </li>
        ))}
      </ul>

      <p className="mt-3 text-[12.5px] text-[var(--muted)]">
        Video links open a YouTube search, so you can pick a teacher you like
        rather than one we guessed at.
      </p>
    </section>
  );
}
