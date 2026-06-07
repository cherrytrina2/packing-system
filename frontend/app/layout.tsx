import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/layout/providers";
import { Shell } from "@/components/layout/shell";

export const metadata: Metadata = {
  title: "Smart Container Loading System",
  description: "Intelligent container loading SaaS MVP for logistics operators"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <Providers>
          <Shell>{children}</Shell>
        </Providers>
      </body>
    </html>
  );
}
