# Proposed Repository Structure

This is a target proposal from the supplied brief, not a verified description of the current repository. Inspect before creating or moving files.

```text
repository/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── lib/
│   │   ├── hooks/
│   │   └── types/
│   ├── public/
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/
│   │   ├── core/
│   │   ├── db/
│   │   ├── dependencies/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── analytics/          (data pipeline: lake, lakehouse, data vault, star schema)
├── docs/
├── project-management/
├── .claude/
├── CLAUDE.md
├── README.md
└── compose.yaml
```

Do not reorganize an existing repository merely to match this proposal. Prefer incremental alignment and document deviations.
