# Issue Lifecycle and Transition Policy

## Defined statuses

- Submitted
- Under Review
- Approved
- Assigned
- In Progress
- Resolved
- Closed
- Rejected
- Duplicate

## Expected high-level flow

`Submitted → Under Review → Approved → Assigned → In Progress → Resolved → Closed`

Rejected and Duplicate are exceptional outcomes and require a mandatory explanation.

## Implementation requirements

- Enforce transition validity in backend domain/service logic.
- Enforce role permissions for each transition.
- Do not accept arbitrary status values from clients.
- Persist a history record for every transition: issue, actor, old status, new status, timestamp, optional reason.
- Make status update and history insert atomic.
- Define whether reopening is supported before implementing it.
- Define who may close a resolved issue and who may mark work resolved.
- Do not infer maintenance-staff permissions from the current role list; resolve the staff identity model first.

## Transition matrix

The source brief gives a sample path but not a complete role-by-role transition matrix. The exact matrix is a required product/architecture decision before implementing status endpoints.
