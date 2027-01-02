# Issue Lifecycle and Transition Policy

## Statuses

`Submitted → Under Review → Approved → With maintenance → In Progress → Resolved → Closed`

"With maintenance" is stored as `assigned`. The chairman can skip it and start the work without an officer.

Rejected and Duplicate are final outcomes and require a reason. Resolved and closed issues can be reopened with a reason.

## Transition matrix (ADR-014, ADR-024)

The chairman of the issue's department makes every change, except while a maintenance officer has the issue. The reporter can only reopen.

| From | To | Who | Reason required |
|---|---|---|---|
| submitted | under_review | chairman | no |
| submitted, under_review | rejected | chairman | yes |
| submitted, under_review | duplicate | chairman | yes (+ optional `duplicate_of_id`) |
| under_review | approved | chairman | no |
| approved | assigned | chairman, by choosing an officer (`POST /issues/{id}/assignment`) | no (instructions are optional) |
| assigned | approved | the officer (returns it) or the chairman (takes it back) | yes |
| assigned | in_progress | the officer, with the number of workers | no |
| approved | in_progress | chairman, without an officer | no (the note can name who does the repair; the reporter sees it) |
| in_progress | resolved | the officer if there is one, otherwise the chairman | no |
| resolved | closed | chairman | no |
| resolved, closed | under_review (reopen) | reporter, chairman | yes |

System administrators see every issue but do not change its status.

## Rules

- Transitions and roles are enforced in `backend/app/services/workflow.py`; `tests/test_workflow_matrix.py` covers every role, status and target.
- Every transition writes a history record (actor, old status, new status, time, reason) in the same transaction.
- The chairman is notified of new and reopened issues, and emailed when the issue is financial or critical.
- The history is append-only.

## The maintenance officer (ADR-024)

- Officers serve all departments. They see an issue only while it is assigned to them, including after they finish it. Taking it back, moving it to another officer or reopening it ends their access.
- While the repair is open, the chairman can move the issue to another officer. Running work carries on with the same workers.
- The officer can change the number of workers and add a note while work is running. The chairman is notified.
- Changes of officer and of the number of workers are in the issue's history, next to the status changes.
