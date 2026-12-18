import { githubLineUrl } from "@/lib/api";

interface Props {
  source: string;
  /** The first line of `source` in the real file. */
  startLine: number;
  /** The lines the question is about, shown at full strength. */
  focusStart: number;
  focusEnd: number;
  path: string;
  repo: string;
  sha: string;
  shortened?: boolean;
}

/**
 * The code box. Every line is plain text — repository contents are never
 * treated as HTML — with real line numbers linking to GitHub at that commit.
 */
export function CodeBlock({
  source,
  startLine,
  focusStart,
  focusEnd,
  path,
  repo,
  sha,
  shortened = false,
}: Props) {
  const lines = source.split("\n");
  const lastLine = startLine + lines.length - 1;

  // Highlighting means "these lines, not the others". When the question is
  // about the whole function there are no others, so the tint would say
  // nothing and only make the block harder to read.
  const highlights =
    !(focusStart <= startLine && focusEnd >= lastLine);

  return (
    <figure className="min-w-0">
      <div className="card overflow-hidden">
        <figcaption className="flex items-center justify-between gap-3 border-b border-[var(--line)] bg-[var(--surface)] px-3.5 py-2">
          <code className="code-box truncate text-[12px] text-[var(--muted)]">
            {path}
          </code>
          <a
            href={githubLineUrl(repo, sha, path, focusStart)}
            target="_blank"
            rel="noreferrer noopener"
            className="shrink-0 text-[12px] text-[var(--muted)] underline decoration-[var(--line-strong)] underline-offset-4 transition-colors hover:text-[var(--text)]"
          >
            GitHub ↗
          </a>
        </figcaption>

        <div className="max-h-[48vh] overflow-auto overscroll-contain py-1.5 md:max-h-[56vh]">
          <pre className="code-box m-0">
            <code>
              {lines.map((line, index) => {
                const lineNumber = startLine + index;
                const focused =
                  highlights &&
                  lineNumber >= focusStart &&
                  lineNumber <= focusEnd;
                return (
                  <span
                    key={lineNumber}
                    className="code-line flex"
                    data-focus={focused}
                  >
                    <a
                      href={githubLineUrl(repo, sha, path, lineNumber)}
                      target="_blank"
                      rel="noreferrer noopener"
                      tabIndex={-1}
                      aria-label={`Line ${lineNumber} on GitHub`}
                      className="mr-3.5 w-9 shrink-0 select-none text-right text-[var(--muted)] transition-colors"
                    >
                      {lineNumber}
                    </a>
                    <span className="min-w-0 whitespace-pre">
                      {line === "" ? " " : line}
                    </span>
                  </span>
                );
              })}
            </code>
          </pre>
        </div>
      </div>

      {shortened ? (
        <p className="mt-2 text-[12.5px] text-[var(--muted)]">
          Only the first 120 lines of this function are shown.
        </p>
      ) : null}
    </figure>
  );
}
