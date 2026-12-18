"use client";

import { useCallback, useEffect, useState } from "react";

type Theme = "light" | "dark";

const STORAGE_KEY = "dmr-theme";

/**
 * Effect 6. The sun becomes a moon while the new theme spreads out in a circle
 * from the button. Where the View Transitions API is missing, the theme simply
 * changes, which is the same instant result reduced motion asks for.
 */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    // The inline script in layout.tsx already set this before first paint.
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "dark" ? "dark" : "light");
  }, []);

  const apply = useCallback((next: Theme) => {
    document.documentElement.setAttribute("data-theme", next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // A blocked localStorage only costs us the memory of the choice.
    }
    setTheme(next);
  }, []);

  const toggle = useCallback(
    (event: React.MouseEvent<HTMLButtonElement>) => {
      const next: Theme = theme === "dark" ? "light" : "dark";
      const root = document.documentElement;

      const reduced = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
      ).matches;

      type DocumentWithTransitions = Document & {
        startViewTransition?: (callback: () => void) => {
          finished: Promise<void>;
        };
      };
      const doc = document as DocumentWithTransitions;

      if (reduced || typeof doc.startViewTransition !== "function") {
        apply(next);
        return;
      }

      // Spread from the middle of the button that was pressed.
      const box = event.currentTarget.getBoundingClientRect();
      const x = ((box.left + box.width / 2) / window.innerWidth) * 100;
      const y = ((box.top + box.height / 2) / window.innerHeight) * 100;
      root.style.setProperty("--theme-x", `${x}%`);
      root.style.setProperty("--theme-y", `${y}%`);
      root.setAttribute("data-theme-spreading", "true");

      const transition = doc.startViewTransition(() => apply(next));
      void transition.finished.finally(() => {
        root.removeAttribute("data-theme-spreading");
      });
    },
    [apply, theme],
  );

  const label = theme === "dark" ? "Switch to light theme" : "Switch to dark theme";

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className="btn btn-secondary h-8 w-8 p-0 text-[var(--muted)] hover:text-[var(--text)]"
    >
      <svg
        viewBox="0 0 24 24"
        className="h-[15px] w-[15px]"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {theme === "dark" ? (
          <path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5Z" />
        ) : (
          <>
            <circle cx="12" cy="12" r="4.2" />
            <path d="M12 2.6v2M12 19.4v2M2.6 12h2M19.4 12h2M5.4 5.4l1.4 1.4M17.2 17.2l1.4 1.4M18.6 5.4l-1.4 1.4M6.8 17.2l-1.4 1.4" />
          </>
        )}
      </svg>
    </button>
  );
}
