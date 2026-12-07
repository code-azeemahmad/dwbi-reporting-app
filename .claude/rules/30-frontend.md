# Frontend rules

- Use Next.js, strict TypeScript, Tailwind CSS, and shadcn/ui.
- Use React Hook Form and Zod for form state and validation.
- Use TanStack Query for server state, fetching, caching, and invalidation.
- Use shared components and feature-oriented modules; avoid duplicating dashboards.
- Treat backend authorization as authoritative; never rely on hidden navigation or route guards for security.
- Implement loading, empty, error, success, and confirmation states.
- Make layouts responsive and accessible, including keyboard navigation and semantic labels.
- Handle upload progress, retryable failures, and incomplete uploads explicitly.
- Keep secrets and privileged AWS configuration out of browser code.
