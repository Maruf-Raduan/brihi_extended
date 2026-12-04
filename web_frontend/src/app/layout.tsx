import type { Metadata, Viewport } from "next";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/noto-sans-bengali";
import "./globals.css";

import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: { default: "ব্রীহি brihi", template: "%s · brihi" },
  description: "Smart rice advice for Bangladeshi farmers: fertilizer, irrigation and variety.",
  icons: { icon: "/icon.png", apple: "/logo.png" },
};

export const viewport: Viewport = {
  themeColor: "#123f1b",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="bn" suppressHydrationWarning>
      <body className="min-h-dvh font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
