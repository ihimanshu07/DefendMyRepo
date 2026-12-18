/**
 * The only decoration on the page: a faint dot grid that fades out before it
 * reaches the content. Pure CSS, no animation, nothing to pause.
 */
export function PageBackground() {
  return <div className="page-grid" aria-hidden="true" />;
}
