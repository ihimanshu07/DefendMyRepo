interface Props {
  count: number;
  current: number;
  answered: boolean[];
  onJump: (index: number) => void;
}

/** Numbers 1 to 10: answered, current, and still empty. */
export function QuestionStepper({ count, current, answered, onJump }: Props) {
  return (
    <nav aria-label="Questions" className="flex flex-wrap items-center gap-1.5">
      {Array.from({ length: count }, (_, index) => {
        const isCurrent = index === current;
        const isAnswered = answered[index] ?? false;
        return (
          <button
            key={index}
            type="button"
            onClick={() => onJump(index)}
            aria-current={isCurrent ? "step" : undefined}
            aria-label={`Question ${index + 1}${
              isAnswered ? ", answered" : ", not answered yet"
            }`}
            className="grid h-8 w-8 place-items-center rounded-full border text-[12px] font-medium tabular-nums transition-colors"
            style={{
              borderColor: isCurrent ? "var(--text)" : "var(--line)",
              background: isCurrent
                ? "var(--text)"
                : isAnswered
                  ? "var(--surface)"
                  : "transparent",
              color: isCurrent
                ? "var(--bg)"
                : isAnswered
                  ? "var(--text)"
                  : "var(--muted)",
            }}
          >
            {index + 1}
          </button>
        );
      })}
    </nav>
  );
}
