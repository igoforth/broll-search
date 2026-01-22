import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactCompiler: true,
  reactStrictMode: true,
  poweredByHeader: false,
  cleanDistDir: true,
  typedRoutes: true,
  typescript: {
    ignoreBuildErrors: true,
  },
  serverExternalPackages: ["@vercel/og", "@resvg/resvg-wasm"],
  cacheComponents: true,
  experimental: {
    // not supported on next 16 w/opennextjs
    // optimizeCss: true,
    // inlineCss: true,
    optimizeServerReact: true,
    optimizePackageImports: [
      "next",
      "d3",
      "framer-motion",
      "lucide-react",
      "recharts",
      "ua-parser-js",
      "@opennextjs/cloudflare",
      "radix-ui",
      "i18next",
      "zod",
    ],
    // sri: {
    //   algorithm: "sha256",
    // },
    // serverSourceMaps: true,
    // serverMinification: true,
    parallelServerCompiles: true,
    webpackBuildWorker: true,
    viewTransition: true,
    useSkewCookie: true,
    useCache: true,
      proxyClientMaxBodySize: "500mb",
      proxyTimeout: 60,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
            destination: "http://localhost:8000/:path*",
      },
    ];
  },
};

export default nextConfig;
