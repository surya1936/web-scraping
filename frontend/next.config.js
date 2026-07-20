/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  swcMinify: true,
  output: 'standalone',

  // /api/v1/* is handled by app/api/v1/[...path]/route.ts, a server-side
  // proxy that attaches the backend API key without exposing it to the
  // browser. No rewrite/CORS config needed here — requests stay same-origin.
}

module.exports = nextConfig