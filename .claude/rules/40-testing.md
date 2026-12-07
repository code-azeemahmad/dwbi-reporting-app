# Testing rules

- Add tests for new behavior and regression tests for fixed defects.
- Backend test stack: pytest; cover authentication, authorization, department isolation, workflows, image authorization, comments, and dashboard aggregation.
- End-to-end stack: Playwright for critical user journeys.
- Test both allowed and denied access paths.
- Verify every permitted and prohibited issue status transition.
- Never use production credentials or production data in tests.
- Report skipped tests and environmental blockers; do not imply they passed.
- Run the narrowest relevant test first, then broader suites when practical.
