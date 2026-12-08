/**
 * Ready-made report text per category. Picking a category fills the title and
 * description, but text the reporter has typed or edited is never overwritten.
 */

const same = (a: string, b: string | null) =>
  b !== null && a.trim() === b.trim();

/** Whether `current` is still exactly the category's template text. */
export function isTemplateText(
  current: string,
  template: string | null,
): boolean {
  return current.trim() !== "" && same(current, template);
}

/**
 * The field's value after switching category: replace it only when it is empty or
 * still the previous category's untouched template.
 */
export function fillFromTemplate(
  current: string,
  previousTemplate: string | null,
  nextTemplate: string | null,
): string {
  const untouched = current.trim() === "" || same(current, previousTemplate);
  return untouched ? (nextTemplate ?? "") : current;
}
