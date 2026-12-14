import type { NextConfig } from "next";

const BACKEND = "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return {
      fallback: [{ source: "/api/:path*", destination: `${BACKEND}/api/:path*` }],
    };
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