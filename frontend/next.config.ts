import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Self-contained server bundle for the production image (see Dockerfile `runner`).
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    instantInsights: {
      // Every page sits under an auth-gated client shell that intentionally withholds
      // {children} until the session is known, so default instant-navigation validation
      // reports each page as a "dropped segment". Validate only segments that opt in.
      validationLevel: "manual-warning",
    },
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
