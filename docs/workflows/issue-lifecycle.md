# Issue Lifecycle and Transition Policy

## Statuses

`Submitted → Under Review → Approved → In Progress → Resolved → Closed`

Rejected and Duplicate are final outcomes and require a reason. Resolved and closed issues can be reopened with a reason.

## Transition matrix (ADR-014)

The chairman of the issue's department makes every change. The reporter can only reopen.

| From | To | Who | Reason required |
|---|---|---|---|
| submitted | under_review | chairman | no |
| submitted, under_review | rejected | chairman | yes |
| submitted, under_review | duplicate | chairman | yes (+ optional `duplicate_of_id`) |
| under_review | approved | chairman | no |
| approved | in_progress | chairman | no (the note can name who does the repair; the reporter sees it) |
| in_progress | resolved | chairman | no |
| resolved | closed | chairman | no |
| resolved, closed | under_review (reopen) | reporter, chairman | yes |

System administrators see every issue but do not change its status.

## Rules

- Transitions and roles are enforced in `backend/app/services/workflow.py`; `tests/test_workflow_matrix.py` covers every role, status and target.
- Every transition writes a history record (actor, old status, new status, time, reason) in the same transaction.
- The chairman is notified of new and reopened issues, and emailed when the issue is financial or critical.
- The history is append-only. Records from before 2026-12-27 can contain the removed status `assigned`; it is displayed, but no issue can enter it.
