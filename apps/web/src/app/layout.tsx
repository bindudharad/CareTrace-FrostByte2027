import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  weight: ["400", "500", "600", "700", "800"],
});

const jetbrains = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "CareTrace 2.0 — The Intelligence Layer Between Hospital and Home",
  description:
    "Privacy-first, claim-verified multilingual care-transition platform with Care Gap Intelligence, Cross-Document Medication Reconciliation, HL7 FHIR R4 Gateway, Teach-Back, and 65-case /eval & Simulation Lab.",
  manifest: "/manifest.json",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${jakarta.variable} ${jetbrains.variable}`}>
      <body className="min-h-screen flex flex-col bg-[#f6f9fb] text-slate-900">
        <Navbar />
        <main className="flex-1">{children}</main>
        <footer className="no-print border-t border-slate-200 bg-white py-5 mt-12">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs text-slate-500">
            <div className="flex items-center gap-2">
              <span className="inline-block h-2 w-2 rounded-full bg-teal-600" />
              <span className="font-semibold text-slate-700">CareTrace</span>
              <span>• Student AI Prototype using 100% synthetic Synthea-style data. Not medical advice.</span>
            </div>
            <div className="flex items-center gap-4">
              <span>Grounded via NIH RxNorm • OpenFDA SPL • NIH MedlinePlus Connect • AHRQ RED</span>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
