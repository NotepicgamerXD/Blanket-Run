const DEFAULT_TITLE = 'Blanket Run — Humanitarian Operations & Logistics';
const DEFAULT_DESCRIPTION =
  'Enterprise humanitarian resource coordination platform for donations intake, batch warehouse inventory, shelter requests, OR-Tools CP-SAT optimization, and last-mile delivery.';

export function setDocumentMetadata(options: { title?: string; description?: string }): void {
  if (typeof document === 'undefined') return;

  const fullTitle = options.title ? `${options.title} — Blanket Run` : DEFAULT_TITLE;
  document.title = fullTitle;

  const desc = options.description || DEFAULT_DESCRIPTION;
  let metaDesc = document.querySelector<HTMLMetaElement>('meta[name="description"]');
  if (!metaDesc) {
    metaDesc = document.createElement('meta');
    metaDesc.name = 'description';
    document.head.appendChild(metaDesc);
  }
  metaDesc.content = desc;

  const ogTitle = document.querySelector<HTMLMetaElement>('meta[property="og:title"]');
  if (ogTitle) ogTitle.content = fullTitle;

  const ogDesc = document.querySelector<HTMLMetaElement>('meta[property="og:description"]');
  if (ogDesc) ogDesc.content = desc;
}
