import type { Metadata } from "next";
import type { ReactNode } from "react";
import { headers } from "next/headers";
import "./globals.css";

export const metadata: Metadata = {
  title: "Nasah Trades",
  description: "Spot swing-trading analysis for crypto traders.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  // Reading request headers opts this layout into dynamic rendering,
  // which Next.js needs in order to apply the per-request CSP nonce.
  headers();

  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}