import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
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
  title: "Anki Short Story Backend",
  description: "Managed billing, auth, and hosted LLM forwarding.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable}`}>
      <body>
        <div className="shell">
          <header className="shell__header">
            <div>
              <p className="eyebrow">Anki Short Story</p>
              <h1 className="shell__title">Managed Backend</h1>
            </div>
          </header>
          <main className="shell__content">{children}</main>
        </div>
      </body>
    </html>
  );
}
