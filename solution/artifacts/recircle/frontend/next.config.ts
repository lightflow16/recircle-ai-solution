import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  // The console embeds this app at 127.0.0.1. Without this, Next blocks its
  // development scripts and the page stays on the server-rendered skeleton.
  allowedDevOrigins: ["127.0.0.1"],
  // Allow embedding inside the operator console (8792 Solution view).
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          // Allow the operator console to embed this application.
          { key: "Content-Security-Policy", value: "frame-ancestors *" },
        ],
      },
    ];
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
