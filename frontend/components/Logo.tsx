/**
 * The mark: a shield holding a command prompt. "Defend", and "your code",
 * in one monoline shape. It inherits the page's ink, so it works in both
 * themes without a second copy.
 */
export function Logo({ withWordmark = true }: { withWordmark?: boolean }) {
  return (
    <span className="flex items-center gap-2">
      <svg
        viewBox="0 0 24 24"
        className="h-[19px] w-[19px] shrink-0"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M12 2.8 19.2 5.5v5.4c0 4.2-2.9 7.3-7.2 8.6-4.3-1.3-7.2-4.4-7.2-8.6V5.5Z"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
          opacity="0.45"
        />
        <path
          d="m9.9 9.6 2.1 2.1-2.1 2.1"
          stroke="var(--accent)"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M13.4 13.8h1.9"
          stroke="var(--accent)"
          strokeWidth="1.7"
          strokeLinecap="round"
        />
      </svg>
      {withWordmark ? (
        <span className="text-[14.5px] font-semibold tracking-[-0.02em]">
          DefendMyRepo
        </span>
      ) : null}
    </span>
  );
}
