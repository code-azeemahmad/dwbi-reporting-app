import { UPLOAD_MAX_BYTES, UPLOAD_MAX_MB } from "@/lib/config";

/** Supporting PDFs on financial requests. The API re-checks everything (file signature included). */

/** A user-facing reason the file cannot be uploaded, or null when it looks fine. */
export function pdfProblem(file: File): string | null {
  const looksLikePdf =
    file.type === "application/pdf" ||
    (file.type === "" && file.name.toLowerCase().endsWith(".pdf"));
  if (!looksLikePdf)
    return `${file.name} is not a PDF. Only PDF files are accepted.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > UPLOAD_MAX_BYTES)
    return `${file.name} is larger than ${UPLOAD_MAX_MB} MB.`;
  return null;
}
