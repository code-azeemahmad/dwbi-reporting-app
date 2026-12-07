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
6. Convenience Officer dashboard and review actions.
7. Chairman dashboard and analytics.
8. Administrator management screens.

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
