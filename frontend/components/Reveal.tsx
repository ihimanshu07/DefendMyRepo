/**
 * Text that arrives the way the page reads it: each word comes in soft and
 * grey, then settles into sharp ink, one after the other.
 *
 * The words are real text in the document, in order, with their spaces, so
 * a screen reader and a text selection both see one ordinary sentence. All
 * the effect does is animate opacity, blur and colour, and `prefers-reduced-
 * motion` turns it off in globals.css.
 */

type Props = {
  text: string;
  /** Milliseconds before the first word starts. */
  delay?: number;
  /** Milliseconds between one word and the next. */
  stagger?: number;
  className?: string;
};

export function Reveal({ text, delay = 0, stagger = 55, className }: Props) {
  // Split on real spaces only, and keep the line breaks the caller asked for.
  const words = text.split(" ");

  return (
    <span className={className}>
      {words.map((word, index) => (
        <span key={`${word}-${index}`}>
          <span
            className="reveal"
            style={{ animationDelay: `${delay + index * stagger}ms` }}
          >
            {word}
          </span>
          {/* An ordinary space, outside the animated box, so the line still
              wraps between words on a narrow screen. */}
          {index < words.length - 1 ? " " : null}
        </span>
      ))}
    </span>
  );
}
