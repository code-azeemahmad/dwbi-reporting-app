# UI/UX and Frontend Design Requirements

## Product experience

Build a professional, university-appropriate, responsive application. The visual system should be consistent across role dashboards and issue workflows.

## Shared application shell

- Sidebar navigation.
- Header.
- User profile menu.
- Notification indicator.
- Responsive mobile navigation.
- Breadcrumbs.
- Consistent page titles and action placement.

## Required screens

1. Login.
2. Teacher dashboard.
3. Create issue form.
4. My Reports.
5. Issue details.
6. Chairman dashboard: issue queue, review actions and analytics.
7. Administrator management screens.

## Reporting form

- Department → Building → Floor → Room dependent selectors.
- Room optional for permitted department-level financial reports.
- Category, title, description, priority.
- Multiple image selection, previews, removal, upload progress, failure recovery.
- Do not allow final submission while required uploads are incomplete or failed.

## Interaction states

All data-driven interfaces should provide:
- loading skeletons;
- useful empty states;
- actionable error states;
- success feedback;
- confirmation dialogs for consequential actions;
- disabled/loading button states during mutations.

## Accessibility and responsiveness

- Semantic headings and form labels.
- Keyboard-operable controls and visible focus.
- Adequate contrast and meaningful status text (not color alone).
- Responsive tables or card alternatives on narrow screens.
- Accessible image descriptions where context is available.

## Shared components

Prefer reusable issue status/priority indicators, location selectors, image gallery/uploader, comments, history timeline, filter controls, dashboard cards, and data tables. Avoid duplicating shared behavior across role dashboards.

## Design system (implemented 2026-12-07)

Visual reference: Design canvas "Facility Issues — UI/UX Redesign" (https://claude.ai/artifact/7CqdCxT2ELQAuEEiaeaXP3), with a design-system board plus desktop and mobile screens.

### Tokens (`frontend/src/app/globals.css`)

- **Status tones:** `tone-neutral | muted | info | progress | warning | high | success | danger | violet | critical`. Each sets a foreground, background and border. Every foreground is at least 6:1 on its own background, so badges stay readable without relying on colour. Use them through `StatusBadge` and `PriorityBadge`, or `var(--tone-*-fg)` for single accents. Never use raw Tailwind palette colours for status.
- **Type scale:** `type-title` (page h1), `type-heading` (section h2), `type-metric` (stat numbers, tabular), `type-overline` (group labels and table headers).
- **Sidebar:** navy `--sidebar` with `--sidebar-primary` for the active-item accent bar (6.4:1).
- **Radius:** `--radius` 10px, with sm/md/lg/xl derived from it. **Motion:** `ease-standard` with 150–200 ms colour and opacity transitions only, all disabled under `prefers-reduced-motion`.
- **Touch targets:** controls are finger-sized by default: at least 40 px high, 44 px for fields and main buttons. The `mouse:` variant (a mouse and a window of at least 640 px) makes them denser, so tablets and phones held sideways keep the large ones. Never use `sm:` to shrink a control. Small links get `tap-area`, which takes taps around them without looking larger.
- **Field text:** 16 px unless `mouse:`; iPhones zoom into fields with smaller text.

### Breakpoints and layout

- Below `lg` (1024 px), the app uses a top bar with a menu sheet. From `lg`, it uses a persistent sidebar grouped into Work and Administration.
- Issue lists are cards below `md` and tables from `md`. The admin Users page follows the same rule.
- Primary actions are sticky at the bottom on phones: issue workflow actions and the report form's submit button.
- Wide content (tables, heatmaps, tab rows) scrolls inside `ScrollArea`, which shows a shadow on each side that has more. Tabs stay in one row under a finger and wrap with a mouse.
- Heights use `dvh`, and bars at the bottom edge add `env(safe-area-inset-bottom)`, so browser bars and the home indicator never cover a button.
- Organization columns are stacked on phones; picking an entry scrolls to the column it fills.
- Stat grids are 2-up on small screens, and an odd last card spans the full row.

### Shared components

| Component | Use |
|---|---|
| `SectionCard` | Every titled panel. It is a `region` named by its heading, with an optional `action` and numbered `step`. |
| `StatCard` | Counts. It links to the filtered list when given an `href`, and a zero value is muted. |
| `DescriptionList` | Label/value details (`dl`). |
| `WorkflowPipeline` | Chairman's queue by stage (New → Under review → Approved → With maintenance → In progress). |
| `EmptyState` / `ErrorState` / `LoadingRows` | Every data view. The compact empty state goes inside cards. |
| `IssueTable` | Issue lists, with stretched-link rows and the reporter shown under the date. |
| `Combobox` | A select with a search box, for long lists such as departments (sign-up, user roles). Every typed word must match, in any order. |
| Row actions | A `DropdownMenu` labelled "Actions for {name}". Deactivate always confirms through `ConfirmDialog`. |
| Filters | Labelled selects, removable chips with Clear all (`features/issues/filter-chips.ts`), and a bottom sheet on phones. |

### Usage rules

- One primary button per view. Destructive actions sit in menus and always confirm.
- Every count shown on a dashboard links to the list it summarises.
- Labels are visible above inputs, not only placeholders. Helper text is linked to its input with `aria-describedby`.
- Use the same status and priority wording everywhere (`lib/labels.ts`), including chart axes.
