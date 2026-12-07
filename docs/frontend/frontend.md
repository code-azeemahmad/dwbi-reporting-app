# Frontend Engineering Guide

## Stack

Next.js, TypeScript, Tailwind CSS, shadcn/ui, React Hook Form, Zod, TanStack Query, Recharts, Lucide React.

## Proposed structure

- `src/app/`: route groups, layouts, pages.
- `src/components/ui/`: shadcn/ui primitives.
- `src/components/layout/`: shared shell/navigation.
- `src/components/issues/`, `forms/`, `dashboard/`, `shared/`.
- `src/features/`: auth, issues, comments, assignments, notifications, dashboard.
- `src/lib/`: API client, auth helpers, utilities, validation.
- `src/hooks/`, `src/types/`.

## Rules

- Enable strict TypeScript.
- Use React Hook Form + Zod for forms.
- Use TanStack Query for server state.
- Centralize API client behavior and error handling.
- Reuse shared components across role dashboards.
- Handle dependent location selectors and reset downstream values when a parent changes.
- Keep authorization on the backend; UI permissions are presentation only.
- Never put AWS credentials or privileged secrets in browser code.
- Implement upload progress, preview, remove, and clear failure states.
- Provide loading, empty, error, success, and confirmation states.
