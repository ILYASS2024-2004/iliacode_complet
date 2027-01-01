const backend = process.env.B6_BACKEND_URL || "http://127.0.0.1:8000";
export default {
  devIndicators: false,
  // A sovereign agent turn can wait on multiple vLLM calls before emitting a tool event.
  experimental: { proxyTimeout: 180_000 },
  async rewrites() {
    return [{ source: "/api/:path*", destination: backend + "/api/:path*" }];
  },
};
