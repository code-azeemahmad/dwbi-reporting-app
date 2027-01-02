# Development Roadmap

Implement incrementally. The phase order below comes from the supplied project brief.

| Phase | Scope | Deliverable |
|---|---|---|
| 1 | Project foundation | Frontend/backend run locally, communicate, DB connection and migrations configured |
| 2 | Database and authentication | Models, migrations, seed data, login, token handling, RBAC, department isolation, role layouts |
| 3 | Department and room management | Configurable departments, buildings, floors, rooms, categories, initial seed |
| 4 | Issue reporting and S3 | Report creation, presigned uploads, metadata, teacher reports/details |
| 5 | Issue review (first built for a convenience officer, now the chairman) | Review, approval/rejection, duplicates, assignment, transitions/history |
| 6 | Chairman | Department oversight, statistics, charts, filters, discussions |
| 7 | Notifications and polish | In-app notifications, responsive/accessibility/error-state polish, security review |
| 8 | Testing and deployment | Automated tests, production containers, EC2, S3/IAM, Nginx, HTTPS, workflow verification |
| 9 | University-wide rollout | 15 departments, three roles, one chairman per department, searchable sign-up |
| 10 | In-app camera | Instant photos and 15-second videos |
| 11 | Sample data | 18 months of made-up issues, room register and work orders for the analytics demo |
| 12 | Lake, lakehouse and warehouse | Raw files, Delta tables, data vault and star schema, built by one command |
| 13 | Analytics dashboards | Department analytics for chairmen, university analytics for the administrator |
| 14 | BI explorer and reports | Self-service charts and monthly reports (instead of Power BI) |
| 15 | Presentation material | Diagrams, data dictionary, concept guide and demo script |
| 16 | Maintenance officer | Chairmen send issues to a central maintenance office, which allocates workers and reports back |
| 17 | AI business intelligence | Chairmen and the administrator ask questions in their own words |
| 18 | Spoken reports | Teachers describe a problem aloud and the form fills itself in |

## Governance

- Start with Phase 1 repository inspection.
- Obtain approval before implementation.
- Complete and verify one phase before requesting approval for the next.
- Do not infer authorization for AWS or production work from the roadmap.
- Update `project-management/tasks.md` and `progress.md` as work is completed.
