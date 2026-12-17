import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { TopBarView } from "@/views/components/TopBarView";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ScienceNet",
  description:
    "Odkrywaj materiały NASA, zarządzaj artykułami i poznaj technologie ScienceNet.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="pl"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <TopBarView />
        <div className="flex flex-1 flex-col">{children}</div>
        <footer className="border-t border-outline bg-surface-container-low/60 py-6 text-center text-xs text-on-surface-variant">
          ScienceNet • Przeglądarka artykułów i zdjęć ze zbioru NASA • 2026 •{" "}
        </footer>
      </body>
    </html>
  );
}
