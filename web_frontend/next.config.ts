import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // The app is a client-driven, signed-in tool (data comes from the API with the user's token), so there is nothing
  // to cache or prerender per route. cacheComponents/partialPrefetching (scaffold defaults) only add constraints.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
