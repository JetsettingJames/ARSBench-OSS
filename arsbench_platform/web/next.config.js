const path = require('path');

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Environment variables
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || '',
  },
  
  // Image optimization for external domains
  images: {
    unoptimized: true,
  },
  
  // Strict mode for better debugging
  reactStrictMode: true,
  
  // Trailing slashes for cleaner URLs
  trailingSlash: false,
  
  // Set the workspace root to this directory (fixes monorepo warning)
  outputFileTracingRoot: path.join(__dirname, './'),
}

module.exports = nextConfig
