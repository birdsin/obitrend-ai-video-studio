/** @type {import('next').NextConfig} */
const nextConfig = { output: process.env.OBITREND_STATIC_EXPORT === '1' ? 'export' : 'standalone' };
export default nextConfig;
