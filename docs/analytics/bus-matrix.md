# Bus matrix

The bus matrix is the plan of a Kimball warehouse. Each row is a business process that becomes a fact table; each column is a dimension. A dimension used by more than one process is *conformed*: it has the same keys and the same meaning everywhere, so results from different processes can be put side by side.

| Business process (fact table) | Date | Department | Room | Category | Priority | Status | Reporter | Issue flags | Vendor |
|---|---|---|---|---|---|---|---|---|---|
| Handling an issue from report to closing (`fct_issue_lifecycle`) | ✓ six roles | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | |
| Changing the status (`fct_status_transition`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ from, to | | | |
| Carrying the backlog (`fct_open_issue_daily`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | | |
| Repairing (`fct_work_order`) | ✓ started, completed | ✓ | ✓ | ✓ | | | | | ✓ |

Date, department, room and category are shared by all four processes.

## What the matrix is used for

**Combining processes.** "Which problems cost the most per issue?" needs issues from one fact and money from another. Each fact is summed by category on its own, then the two results are joined. This is called drill-across. Joining the facts directly would count an issue once per repair. See [demo/3-drill-across.sql](demo/3-drill-across.sql).

**Refusing questions that have no answer.** A repair job has no priority column, so "repair cost by priority" has no tick. The Explorer reads the same rule from the semantic model and does not offer that split.

**Growing.** A new process, such as room bookings, would be a new row that reuses the date, department and room columns.

## Bus matrix at a finer level

| Fact table | Type | One row is | Rows |
|---|---|---|---|
| `fct_issue_lifecycle` | Accumulating snapshot | one issue, updated as it moves on | 6,000 |
| `fct_status_transition` | Transaction | one status change | 34,585 |
| `fct_open_issue_daily` | Periodic snapshot | one open issue at the end of one day | 57,059 |
| `fct_work_order` | Transaction | one repair job | 5,494 |
