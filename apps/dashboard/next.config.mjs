/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  // postgres (postgres.js) uses node APIs; keep it out of the client bundle.
  serverExternalPackages: ["postgres"],
};

export default nextConfig;
