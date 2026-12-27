# Ten-minute demo

The idea: change one issue in the application and follow it through every layer.

This flow was rehearsed on a separate copy of the system, not on the live database. Practise it once yourself, with a clock.

## Before the audience arrives

1. Open the Supabase project and make sure it is not paused; signing in needs it.
2. Start the application: `docker compose up -d`, then open `http://localhost:3000`.
3. Close other heavy programs. The pipeline takes one to two minutes, longer on a busy machine.
4. Sign in as a **teacher** of Computer Science and report an issue, for example "Projector not working" in room N4, priority Medium. Avoid Critical and Financial: those send an email to the chairman if email is configured.
5. Refresh the warehouse once: `docker compose --profile analytics run --rm analytics run`. Your issue is now in every layer with the status "Submitted".
6. Write the lineage page: `docker compose --profile analytics run --rm analytics docs` (three to five minutes).
7. Open, in separate browser profiles or browsers, so that the sign-ins do not replace each other:
   - the chairman of Computer Science, on the issue you reported;
   - the administrator, on **Analytics**;
   - the chairman of Civil Engineering, on **Analytics**.
8. Open the file `analytics/dbt/target/static_index.html` and a terminal in the project folder. Paste this into the terminal; it makes the later commands short:

   ```bash
   lake() { docker compose --profile analytics run --rm analytics "$@"; }
   ask() { docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d warehouse' < docs/analytics/demo/$1*.sql; }
   ```

## The demo

### 0:00 The problem (1 minute)

> "The application records issues. It can tell you what is open now. It cannot tell you which problems belong to the monsoon, what a room was before it was rebuilt, or what repairs cost, because that is not in its database. So I built a warehouse."

Show the diagram in [README.md](README.md). Say that the data is made up.

### 1:00 Change something (1 minute)

As the chairman, start the review of the issue and approve it. In the terminal, start the pipeline:

```bash
lake run
```

### 2:00 While it runs: the design (2 minutes)

- [Bus matrix](bus-matrix.md): four processes, shared dimensions.
- [Star schema](star-schema.md): point at the grain and at the six dates.
- [Data vault](data-vault.md): one room, two sources, two satellites.

When the terminal says "tests passed", explain that a failed test would have kept the old data online.

### 4:00 Follow the issue (2 minutes)

```bash
lake history issues                # lakehouse: a new version, because something changed
lake query "SELECT status, count(*) AS issues FROM issues GROUP BY status ORDER BY status" --version 0
lake query "SELECT status, count(*) AS issues FROM issues GROUP BY status ORDER BY status"
ask 2                              # data vault: both versions of the issue
ask 1                              # star schema: room EE-106, lecture theatre, then lab
```

Each `lake` command needs 10 to 20 seconds to start. If time is short, leave out the second query.

### 6:00 Business intelligence (3 minutes)

As the administrator, on **Analytics**:

1. **Overview**: the figures and "Data as of", which is now a minute old.
2. **Explorer**, "Which problems belong to a season?": the heatmap. Wiring and plumbing stand out in the monsoon.
3. Choose measure **Issues**, split by **Department**. Select a department in the chart and drill down to its rooms. Name the operations as you go: slice, drill down, roll up.
4. **Show SQL**: a star join, written by the semantic model.
5. **Monthly report**: the text summary, then "Print or save as PDF".

### 9:00 Who may see what (1 minute)

Show the Civil chairman's Analytics page: the same page, only their department, and no Departments tab. Then:

```bash
ask 6                              # the application's login: no scope, no rows
```

Close with the tests: "200 checks run before anything is published."

## If something goes wrong

| Problem | What to do |
|---|---|
| Sign-in fails | The Supabase project may be paused. Resume it, wait a few minutes. Meanwhile show the documents and `ask 1`, `ask 3` and `ask 6`, which need only the local warehouse |
| The pipeline is slow | Continue with the Explorer; the old data stays online until the new one is ready |
| The pipeline fails | `lake status` shows why. The dashboards still work: that is the point of publishing only tested data |
| "Analytics is not available" | `docker compose up -d db backend` |
| No time for the live change | Show `ask 1` for history; it does not depend on a new run |

## Afterwards

Your test issue stays in the application. As the chairman, take it on to Resolved and Closed. (An approved issue can no longer be rejected.)

If there are questions, the answers are in [concepts.md](concepts.md). Queries 4 and 5 are ready for "why not query the application directly?":

```bash
ask 4
ask 5
```
