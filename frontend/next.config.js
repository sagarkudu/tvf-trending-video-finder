
/** @type {import('next').NextConfig} */

const nextConfig = {
  reactStrictMode: true,

  swcMinify: true,

  images: {
    domains: [
      "i.ytimg.com",
      "img.youtube.com",
      "picsum.photos",
      "source.unsplash.com",
      "via.placeholder.com",
      "images.unsplash.com"
    ]
  },

  env: {
    NEXT_PUBLIC_API_URL:
      process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
  }
};

module.exports = nextConfig;
