"use client";

import { PageHeader } from "@/components/shared/page-header";
import { EntityColumn } from "@/features/admin/entity-column";
import { useCategories, useOrgMutation } from "@/features/organization/api";

export default function CategoriesPage() {
  const categories = useCategories(true);
  const save = useOrgMutation("categories");
  return (
    <div className="max-w-2xl">
      <PageHeader
        title="Issue categories"
        description="Categories offered when reporting, with optional ready-made text for the report form. Financial categories capture cost details, may be department-wide, and require chairman approval."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Categories" },
        ]}
      />
      <EntityColumn
        title="Categories"
        items={categories.data?.map((c) => ({
          id: c.id,
          label: c.name,
          sublabel:
            [c.is_financial ? "Financial" : null, c.description]
              .filter(Boolean)
              .join(" · ") || undefined,
          is_active: c.is_active,
          values: {
            name: c.name,
            description: c.description ?? "",
            is_financial: String(c.is_financial),
            template_title: c.template_title ?? "",
            template_description: c.template_description ?? "",
          },
        }))}
        isPending={categories.isPending}
        error={categories.error}
        fields={[
          { name: "name", label: "Category name", required: true },
          { name: "description", label: "Description (optional)" },
          {
            name: "is_financial",
            label: "Financial request category",
            type: "checkbox",
          },
          {
            name: "template_title",
            label: "Ready-made issue title (optional)",
            hint: "Filled in on the report form when this category is picked. At least 3 characters.",
          },
          {
            name: "template_description",
            label: "Ready-made issue description (optional)",
            type: "textarea",
            hint: "Reporters can edit it before submitting. Leave empty for no ready-made text.",
          },
        ]}
        save={save.mutateAsync}
      />
    </div>
  );
}
