import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import BaseLayout from "./components/BaseLayout";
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
  title: "Mr. Agent",
  description: "Let's build something.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">
        <BaseLayout>{children}</BaseLayout>
      </body>
    </html>
  );
}
