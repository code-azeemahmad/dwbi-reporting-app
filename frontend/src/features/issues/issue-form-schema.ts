import { z } from "zod";

const optionalId = z.string().optional().or(z.literal(""));
const money = z
  .string()
  .trim()
  .regex(/^\d{1,10}(\.\d{1,2})?$/, "Enter an amount like 1500 or 1500.50")
  .optional()
  .or(z.literal(""));

export const issueFormSchema = z
  .object({
    department_id: z.string().min(1, "Select a department"),
    building_id: optionalId,
    floor_id: optionalId,
    room_id: optionalId,
    category_id: z.string().min(1, "Select a category"),
    title: z
      .string()
      .trim()
      .min(3, "Title must be at least 3 characters")
      .max(200),
    description: z.string().trim().min(1, "Describe the problem").max(5000),
    priority: z.enum(["low", "medium", "high", "critical"]),
    is_financial: z.boolean(),
    estimated_cost: money,
    requested_budget: money,
    justification: z.string().max(5000).optional(),
  })
  .superRefine((values, ctx) => {
    // Room may be omitted for any issue; building and floor only for financial requests.
    if (!values.is_financial) {
      if (!values.building_id)
        ctx.addIssue({
          code: "custom",
          path: ["building_id"],
          message: "Select a building",
        });
      if (!values.floor_id)
        ctx.addIssue({
          code: "custom",
          path: ["floor_id"],
          message: "Select a floor",
        });
    }
  });

export type IssueFormValues = z.infer<typeof issueFormSchema>;

export function toPayload(values: IssueFormValues, uploadIds: string[]) {
  const orNull = (v?: string) => (v ? v : null);
  return {
    department_id: values.department_id,
    building_id: orNull(values.building_id),
    floor_id: orNull(values.floor_id),
    room_id: orNull(values.room_id),
    category_id: values.category_id,
    title: values.title.trim(),
    description: values.description.trim(),
    priority: values.priority,
    estimated_cost: values.is_financial ? orNull(values.estimated_cost) : null,
    requested_budget: values.is_financial
      ? orNull(values.requested_budget)
      : null,
    justification: values.is_financial
      ? orNull(values.justification?.trim())
      : null,
    upload_ids: uploadIds,
  };
}
