# Product Requirements Document

## Product

**University Facility & Classroom Issue Management System**

## Problem

Facility problems are currently reported informally. Management lacks a centralized record for evidence, review, assignment, discussion, and resolution tracking.

## Vision

Provide a secure, auditable platform where teachers report facility issues with photographs and authorized department management reviews, assigns, tracks, and resolves them.

## Initial deployment and scalability

- Initial users: Computer Science Department.
- Initial physical environment: two-story building with 12 rooms.
- Future requirement: multiple departments and buildings.
- The initial values are seed/configuration data, not hardcoded application assumptions.

## User roles

### Teacher / Reporter
Can authenticate, create reports, upload multiple photographs, view own reports, track status, read reporter-visible comments, and receive relevant notifications. Cannot see other teachers' private reports by default.

### Convenience Officer
Can review department issues, inspect evidence, approve/reject with reasons, identify duplicates, set priority, assign maintenance staff, update progress, comment, inspect history, and mark completed work resolved.

### Chairman
Has department-wide oversight, dashboards, filters, issue/evidence/history visibility, management discussions, internal comments, approval of high-priority or financial requests where required, and monitoring of delayed/unresolved issues.

### System Administrator
Manages users, departments, buildings, floors, rooms, categories, roles, user-department associations, and system settings; has system-wide visibility.

## Issue lifecycle

Normal flow:
`Submitted → Under Review → Approved → Assigned → In Progress → Resolved → Closed`

Exceptional outcomes:
`Rejected`, `Duplicate`

Every transition records old status, new status, actor, timestamp, and optional explanation. Rejection and duplicate outcomes require a reason. Backend rules must validate permitted transitions and role permissions.

## Initial categories

Wiring / Electrical, Lighting, Cleanliness, Furniture, Plumbing, Infrastructure, Financial, Other.

Categories are database-configured and administratively manageable. Financial issues may include estimated cost, requested budget, justification, and supporting documents. Room selection is optional for department-wide financial issues.

## Core experiences

- Login and role-specific dashboard.
- Teacher issue creation and My Reports.
- Issue detail with gallery, comments, history, and assignments.
- Officer review and assignment workflow.
- Chairman analytics and oversight.
- Administrator configuration screens.
- In-app notifications.

## Non-goals for initial release

- Email notifications (later phase).
- Microservices.
- Public image hosting.
- Hardcoded department/building/room configuration.

## Success criteria

- Teachers can submit complete reports with multiple successfully uploaded images.
- Unauthorized users cannot access another reporter's private report or another department's data.
- Officers can review, assign, and track issues with auditable transitions.
- Chairman can view department-level statistics and unresolved/delayed issues.
- Administrators can configure organizational locations and categories.
- The application passes agreed automated tests and can be deployed with private S3 storage and HTTPS.

## Open product decisions

The supplied specification does not fully define: maintenance-staff account/role lifecycle, exact financial approval thresholds, duplicate matching rules, SLA/delay calculation, issue-number format, refresh-token persistence model, and detailed notification recipient matrix. Resolve these before implementing the affected workflows.
