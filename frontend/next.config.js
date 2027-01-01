const { PHASE_DEVELOPMENT_SERVER } = require('next/constants');

/** @type {import('next').NextConfig} */
const nextConfig = {
  trailingSlash: true,
  images: {
    unoptimized: true,
  },
};

module.exports = (phase) => ({
  ...nextConfig,
  ...(phase === PHASE_DEVELOPMENT_SERVER
    ? {
        async rewrites() {
          const backend = process.env.OPENMCPBUILD_API_ORIGIN || 'http://127.0.0.1:8000';
          return [{ source: '/api/v1/:path*', destination: `${backend}/api/v1/:path*` }];
        },
      }
    : { output: 'export' }),
});
