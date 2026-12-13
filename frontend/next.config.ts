import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  // En desarrollo sin Nginx (npm run dev), /api se redirige al backend local
  async rewrites() {
    if (process.env.NODE_ENV !== "development") return [];
    const target = process.env.API_DEV_TARGET ?? "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${target}/api/:path*` }];
  },
};

export default nextConfig;
