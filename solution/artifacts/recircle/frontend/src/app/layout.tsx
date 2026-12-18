import type { Metadata } from "next";
import "./globals.css";
import TopBar from "@/components/TopBar";
import LenisProvider from "@/components/LenisProvider";
import AuthGate from "@/components/AuthGate";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: "ReCircle AI · Returns-to-resale",
  description: "Product- and return-aware hybrid AI for retail returns recovery. Proof of concept with synthetic data.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN">
      <body className="flex min-h-screen flex-col">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-white focus:px-3 focus:py-2">
          Skip to content
        </a>
        <AuthProvider>
          <LenisProvider>
            <TopBar />
            <main id="main" className="flex-1">
              <AuthGate>{children}</AuthGate>
            </main>
            <footer className="bg-charcoal text-[12.5px] text-grey">
              <div className="mx-auto flex max-w-[1360px] flex-wrap justify-between gap-2 px-4 py-5 md:px-8">
                <span>ReCircle AI · Proof of concept · Synthetic data only · Case B Retail</span>
                <span>Agents recommend. People approve safety and disposition. Refunds follow the refund policy service.</span>
              </div>
            </footer>
          </LenisProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
