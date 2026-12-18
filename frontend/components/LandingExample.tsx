import { CodeBlock } from "@/components/CodeBlock";

/**
 * One real example, below the first screen, labelled so it is never mistaken
 * for the student's own result. The only written-in content in the app.
 */
const EXAMPLE_SOURCE = `def reserve_bed(room_id: int, guest: str) -> dict:
    free = count_free_beds(room_id)
    if free <= 0:
        raise NoBedsLeft(room_id)
    booking = {"room": room_id, "guest": guest}
    db.execute(
        "INSERT INTO bookings (room, guest) VALUES (?, ?)",
        (room_id, guest),
    )
    db.commit()
    return booking`;

export function LandingExample() {
  return (
    <section
      aria-labelledby="example-heading"
      className="mx-auto w-full max-w-5xl px-6 pb-20"
    >
      <div className="border-t border-[var(--line)] pt-12">
        <span className="badge">An example, not your result</span>
        <h2
          id="example-heading"
          className="mt-4 text-[clamp(1.4rem,3vw,1.9rem)]"
        >
          This is what one question looks like
        </h2>

        <div className="mt-8 grid gap-6 lg:grid-cols-[1.05fr_1fr]">
          <CodeBlock
            source={EXAMPLE_SOURCE}
            startLine={41}
            focusStart={42}
            focusEnd={44}
            path="app/bookings.py"
            repo="example/hostel"
            sha="main"
          />

          <div className="min-w-0">
            <p className="text-[12.5px] text-[var(--muted)]">Question 3 of 10</p>
            <p className="mt-2 text-[clamp(1.05rem,2vw,1.3rem)] font-semibold leading-snug tracking-[-0.025em]">
              Two students book the last bed at the same moment. What happens
              between lines 42 and 44?
            </p>

            <div className="card mt-5 p-4">
              <p className="text-[12.5px] font-medium text-[var(--muted)]">
                A student&rsquo;s answer
              </p>
              <p className="mt-1.5 text-[14px] leading-relaxed">
                Both requests read{" "}
                <code className="code-box text-[12.5px]">free</code> as 1 before
                either inserts, so the check on line 43 passes twice and the room
                ends up double booked. The read and the write need to be one
                transaction, or the room needs a unique constraint.
              </p>

              <div className="mt-4 flex items-baseline gap-2 border-t border-[var(--line)] pt-3.5">
                <span
                  className="text-[22px] font-semibold tracking-[-0.03em] tabular-nums"
                  style={{ color: "var(--high)" }}
                >
                  9
                </span>
                <span className="text-[13.5px] text-[var(--muted)]">
                  out of 10
                </span>
              </div>
              <p className="mt-2 text-[13.5px] leading-relaxed text-[var(--muted)]">
                <span className="font-medium text-[var(--text)]">Good:</span> you
                named the race between the read and the insert, and gave a real
                fix.{" "}
                <span className="font-medium text-[var(--text)]">Missing:</span>{" "}
                which isolation level would be enough.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
