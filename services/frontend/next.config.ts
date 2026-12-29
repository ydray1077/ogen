import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The Docker image runs the small self-contained server; the EC2 deploy still uses "next start", which needs the default.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // The school regulations are uploaded through a server action: up to 10 MB, sent on as base64.
  experimental: { serverActions: { bodySizeLimit: "15mb" }, proxyClientMaxBodySize: "15mb" },
};

export default nextConfig;
