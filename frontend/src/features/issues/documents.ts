/** Supporting PDFs on financial requests. The API re-checks everything (file signature included). */
export const MAX_DOCUMENT_BYTES = 10 * 1024 * 1024;
export const MAX_DOCUMENTS = 5;

/** A user-facing reason the file cannot be uploaded, or null when it looks fine. */
export function pdfProblem(file: File): string | null {
  const looksLikePdf =
    file.type === "application/pdf" ||
    (file.type === "" && file.name.toLowerCase().endsWith(".pdf"));
  if (!looksLikePdf)
    return `${file.name} is not a PDF. Only PDF files are accepted.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > MAX_DOCUMENT_BYTES)
    return `${file.name} is larger than 10 MB.`;
  return null;
}
