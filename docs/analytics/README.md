# Data warehouse and business intelligence

This part of the project turns the issue-reporting application into a source for analysis. A teacher reports a broken fan; some minutes later the report is a row in a star schema, and a chairman or the administrator can compare it with 18 months of history.

```mermaid
flowchart LR
    subgraph Sources
        A[("Application<br/>PostgreSQL")]
        B["Room register<br/>CSV"]
        C["Repair work orders<br/>CSV"]
    end
    subgraph Files
        D["Bronze<br/>data lake<br/>Parquet and CSV"]
        E["Silver<br/>lakehouse<br/>Delta tables"]
    end
    subgraph Warehouse["Warehouse (PostgreSQL)"]
        F["Data vault<br/>hubs, links, satellites"]
        G["Star schema<br/>4 facts, 9 dimensions"]
    end
    subgraph App["Inside the application"]
        H["Semantic model"]
        I["Dashboards<br/>Explorer<br/>Monthly report"]
    end
    A --> D
    B --> D
    C --> D
    D --> E --> F --> G --> H --> I
```

## Read this first

| Document | What it answers |
|---|---|
| [Demo script](demo-script.md) | What to show in ten minutes, with the commands |
| [Concepts and likely questions](concepts.md) | Why each concept is here, and how to defend it |
| [Architecture](architecture.md) | What happens to a row on its way, and what happens when something fails |
| [Bus matrix](bus-matrix.md) | Which business processes share which dimensions |
| [Star schema](star-schema.md) | Facts, dimensions, grain and measures, with diagrams |
| [Data vault](data-vault.md) | Hubs, links and satellites, with a diagram |
| [Source to target](source-to-target.md) | Where every table comes from and which rules it passes |
| [Data dictionary](data-dictionary.md) | Every column of the star schema |
| [Demo queries](demo/) | Six SQL files that show the ideas directly |

The commands of the pipeline are in [analytics/README.md](../../analytics/README.md). The decisions behind it are ADR-017 (warehouse), ADR-018 (sample data) and ADR-019 (business intelligence in code) in [decisions.md](../architecture/decisions.md).

## Size

After the run of 27 December 2026:

| | Rows |
|---|---|
| Issues | 6,000 |
| Status changes | 34,585 |
| Daily snapshot of open issues | 57,059 |
| Repair work orders | 5,494 |
| Rooms, and versions of rooms | 174 and 191 |
| Automatic data tests passed | 200 |

## The data is made up

The issues, the room register and the work orders were generated for this project. The generator is in `backend/app/seed/sample/`, and its assumptions (what breaks, in which season, how long a repair takes) are invented. The patterns in the charts were therefore put there on purpose; they say nothing about the real university. Every analytics page shows "Includes sample data" while this is the case.
