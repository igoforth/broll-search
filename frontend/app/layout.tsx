import { Suspense } from "react";
import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { Sidebar } from "@/components/layout/sidebar";
import { MobileNav } from "@/components/layout/mobile-nav";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "B-Roll Search",
  description: "AI-powered B-roll footage search",
};

export default function RootLayout({
  children,
  modal,
}: Readonly<{
  children: React.ReactNode;
  modal: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        <Providers>
          <div className="flex h-screen flex-col md:flex-row">
            <header className="flex h-14 items-center border-b px-4 md:hidden">
              <Suspense>
                <MobileNav />
              </Suspense>
              <span className="ml-2 font-semibold">B-Roll Search</span>
            </header>
            <Suspense>
              <Sidebar />
            </Suspense>
            <main className="flex-1 overflow-auto p-4 md:p-6">{children}</main>
            {modal}
          </div>
        </Providers>
      </body>
    </html>
  );
}
