import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    return [
      { source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" },
      { source: "/auth/v1/:path*", destination: "http://127.0.0.1:55321/auth/v1/:path*" },
      { source: "/rest/v1/:path*", destination: "http://127.0.0.1:55321/rest/v1/:path*" },
      { source: "/storage/v1/:path*", destination: "http://127.0.0.1:55321/storage/v1/:path*" },
      { source: "/realtime/v1/:path*", destination: "http://127.0.0.1:55321/realtime/v1/:path*" },
    ]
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
