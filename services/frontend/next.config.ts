import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The school regulations are uploaded through a server action: up to 10 MB, sent on as base64.
  experimental: { serverActions: { bodySizeLimit: "15mb" }, proxyClientMaxBodySize: "15mb" },
};

export default nextConfig;
