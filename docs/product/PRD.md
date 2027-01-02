# Product Requirements Document

## Product

**University Facility & Classroom Issue Management System**

## Problem

Facility problems are currently reported informally. Management lacks a centralized record for evidence, review, discussion, and resolution tracking.

## Vision

Provide a secure, auditable platform where teachers report facility issues with photographs and each department's chairman reviews them, has them repaired, and tracks them until they are closed.

## Initial deployment and scalability

- University-wide since 2026-12-27 (ADR-015): 15 departments, each with one chairman.
- Computer Science has two buildings: lecture theatres (N1–N6 ground floor, N7–N12 first floor) and labs (Lab 1–2 ground floor, Lab 3–4 first floor). The other departments start with placeholder rooms.
- The initial values are seed/configuration data, not hardcoded application assumptions.

## User roles

### Teacher / Reporter
Belongs to one department. Can authenticate, create reports, upload multiple photographs, take photos and short videos with the in-app camera, view own reports, track status, read reporter-visible comments, and receive relevant notifications. Cannot see other teachers' private reports by default.

### Chairman
One per department. Handles every issue in the department: inspects evidence, approves/rejects with reasons, identifies duplicates, sets priority, starts and resolves work, and closes issues. Also has dashboards, filters, history, private notes, and monitoring of delayed/unresolved issues, and can report issues.

### Maintenance Officer
Serves all departments (ADR-024). Receives approved issues from chairmen, allocates workers, reports progress to the chairman, and marks the repair resolved or returns the issue with a reason. Sees only the issues assigned to them, and no analytics.

### System Administrator
Manages users, departments, buildings, floors, rooms, categories, roles, user-department associations, and system settings; has system-wide visibility.

## Issue lifecycle

Normal flow:
`Submitted → Under Review → Approved → With maintenance → In Progress → Resolved → Closed`

Exceptional outcomes:
`Rejected`, `Duplicate`

Every transition records old status, new status, actor, timestamp, and optional explanation. Rejection and duplicate outcomes require a reason. Backend rules must validate permitted transitions and role permissions.

## Initial categories

Wiring / Electrical, Lighting, Cleanliness, Furniture, Plumbing, Infrastructure, Financial, Other.

Categories are database-configured and administratively manageable. Financial issues may include estimated cost, requested budget, justification, and supporting documents. Room selection is optional for department-wide financial issues.

## Core experiences

- Login and role-specific dashboard.
- Teacher issue creation and My Reports.
- Issue detail with gallery, comments, and history.
- Chairman review workflow, analytics and oversight.
- Sign-up with a searchable department list, for staff emails only.
- Administrator configuration screens.
- Analytics from a data warehouse: dashboards, a self-service explorer and a monthly report, for one department (chairman) or the university (administrator).
- In-app notifications.

## Analytics and course requirements

The project is also coursework for data warehousing and business intelligence. It has to show a data lake, a lakehouse, a data vault, a star schema and a Kimball bus, each with a real purpose, and offer in code what Power BI would (ADR-019). The analysis uses generated sample data (ADR-018), and every analytics page says so. Details: [docs/analytics](../analytics/README.md).

Teachers have no analytics. Reporters are never named in the warehouse. Real-time data, forecasts and a hosted warehouse are not included.

## Non-goals for initial release

- Email notifications (added later as an option, ADR-011).
- Microservices.
- Public image hosting.
- Hardcoded department/building/room configuration.

## Success criteria

- Teachers can submit complete reports with multiple successfully uploaded images.
- Unauthorized users cannot access another reporter's private report or another department's data.
- Chairmen can review, progress, and close their department's issues with auditable transitions.
- Chairmen can view department-level statistics and unresolved/delayed issues.
- Administrators can configure organizational locations and categories.
- Chairmen and the administrator can analyse history, combine issues with rooms and repair costs, and answer new questions without a developer.
- Every published analytics figure comes from data that passed the pipeline's tests.
- The application passes agreed automated tests and can be deployed with private S3 storage and HTTPS.

## Open product decisions

The supplied specification does not fully define: exact financial approval thresholds, duplicate matching rules, SLA/delay calculation, issue-number format, refresh-token persistence model, and detailed notification recipient matrix. Resolve these before implementing the affected workflows.
