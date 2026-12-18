"use client";

import { useEffect, useState } from "react";

interface Props {
  score: number;
  outOf: number;
  tone: "high" | "mid" | "low";
}

const SIZE = 132;
const STROKE = 3;
const RADIUS = (SIZE - STROKE) / 2;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/**
 * The ring draws itself and the number counts up, once, over 1.2 seconds.
 * The number is always present, so colour is never the only signal.
 */
export function ScoreRing({ score, outOf, tone }: Props) {
  const [drawn, setDrawn] = useState(false);
  const [shown, setShown] = useState(score);

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setDrawn(true);
      setShown(score);
      return;
    }

    setShown(0);
    const start = performance.now();
    const DURATION = 1200;
    let frame = requestAnimationFrame(() => {
      setDrawn(true);
      const tick = (now: number) => {
        const progress = Math.min((now - start) / DURATION, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        setShown(Math.round(score * eased));
        if (progress < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    });

    return () => cancelAnimationFrame(frame);
  }, [score]);

  const fraction = outOf > 0 ? score / outOf : 0;
  const offset = drawn ? CIRCUMFERENCE * (1 - fraction) : CIRCUMFERENCE;
  const colour = `var(--${tone})`;

  return (
    <div className="relative shrink-0" style={{ width: SIZE, height: SIZE }}>
      <svg
        width={SIZE}
        height={SIZE}
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        aria-hidden="true"
        className="-rotate-90"
      >
        <circle
          className="ring-track"
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={RADIUS}
          fill="none"
          strokeWidth={STROKE}
        />
        <circle
          className="ring-fill"
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={RADIUS}
          fill="none"
          stroke={colour}
          strokeWidth={STROKE}
          strokeLinecap="round"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
        />
      </svg>

      <div className="absolute inset-0 grid place-items-center">
        <div className="text-center">
          <div className="text-[38px] font-semibold leading-none tracking-[-0.04em] tabular-nums">
            {shown}
          </div>
          <div className="mt-1 text-[12px] text-[var(--muted)]">
            out of {outOf}
          </div>
        </div>
      </div>
    </div>
  );
}
