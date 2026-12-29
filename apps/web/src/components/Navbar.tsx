"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  Contrast,
  FlaskConical,
  Home,
  ShieldCheck,
  Stethoscope,
  Type,
  WifiOff,
} from "lucide-react";
import { fetchHealth } from "@/lib/api";

export function Navbar() {
  const pathname = usePathname();
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [isOfflineBrowser, setIsOfflineBrowser] = useState(false);
  const [largeText, setLargeText] = useState(false);
  const [highContrast, setHighContrast] = useState(false);

  useEffect(() => {
    // Register PWA offline shell service worker
    if (typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }

    const updateOnline = () => setIsOfflineBrowser(!navigator.onLine);
    updateOnline();
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOnline);

    let active = true;
    fetchHealth()
      .then((h) => {
        if (active) setApiOnline(h.status === "ok");
      })
      .catch(() => {
        if (active) setApiOnline(false);
      });

    return () => {
      active = false;
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOnline);
    };
  }, []);

  const toggleLargeText = () => {
    const next = !largeText;
    setLargeText(next);
    document.documentElement.dataset.largeText = next ? "true" : "false";
  };

  const toggleHighContrast = () => {
    const next = !highContrast;
    setHighContrast(next);
    document.documentElement.dataset.highContrast = next ? "true" : "false";
  };

  const navItems = [
    { href: "/", label: "Overview", icon: Home },
    { href: "/workspace", label: "Clinical Workspace", icon: Stethoscope },
    { href: "/eval", label: "Simulation & /eval Lab", icon: FlaskConical },
  ];

  return (
    <header className="no-print sticky top-0 z-40 border-b border-slate-200/90 bg-white/95 backdrop-blur-md">
      <div className="bg-slate-900 text-slate-100 text-[11px] py-1.5 px-4 text-center tracking-wide">
        <span className="font-semibold text-teal-300">STUDENT PROTOTYPE • 100% SYNTHETIC DATA ONLY:</span>{" "}
        Educational healthcare AI demonstration — never enter real patient data. Not medical advice. For emergencies call 911 / 108 / 112.
      </div>

      {isOfflineBrowser && (
        <div className="bg-amber-600 text-white text-xs font-bold py-1.5 px-4 text-center flex items-center justify-center gap-2">
          <WifiOff className="h-3.5 w-3.5" />
          <span>Offline Care Mode — External FDA/NIH APIs unavailable; cached synthetic plans are explicitly labeled with retrieval timestamps.</span>
        </div>
      )}

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="h-9 w-9 rounded-xl bg-teal-600 text-white flex items-center justify-center shadow-sm group-hover:bg-teal-700 transition-colors">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <div className="font-extrabold text-slate-900 tracking-tight text-lg flex items-center gap-1.5">
              CareTrace
              <span className="text-[10px] font-semibold uppercase tracking-wider bg-teal-50 text-teal-800 border border-teal-200 px-1.5 py-0.5 rounded-md">
                2.0
              </span>
            </div>
            <div className="text-[11px] text-slate-500 hidden sm:block">
              The Intelligence Layer Between Hospital &amp; Home
            </div>
          </div>
        </Link>

        <nav className="flex items-center gap-1 sm:gap-1.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-semibold transition-colors ${
                  active
                    ? "bg-teal-50 text-teal-800 border border-teal-200"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="hidden sm:inline">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={toggleLargeText}
            aria-pressed={largeText}
            title="Toggle Large Accessible Text (A+)"
            className={`inline-flex items-center gap-1 px-2 py-1.5 rounded-lg border text-xs font-bold transition-colors cursor-pointer ${
              largeText
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
            }`}
          >
            <Type className="h-3.5 w-3.5" />
            <span>A+</span>
          </button>

          <button
            type="button"
            onClick={toggleHighContrast}
            aria-pressed={highContrast}
            title="Toggle High-Contrast Accessibility Mode"
            className={`inline-flex items-center gap-1 px-2 py-1.5 rounded-lg border text-xs font-bold transition-colors cursor-pointer ${
              highContrast
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
            }`}
          >
            <Contrast className="h-3.5 w-3.5" />
          </button>

          <div
            className={`hidden md:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-full border text-xs font-medium ${
              apiOnline === true
                ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                : apiOnline === false
                  ? "bg-rose-50 text-rose-800 border-rose-200"
                  : "bg-slate-100 text-slate-600 border-slate-200"
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            <span>{apiOnline === true ? "API Ready" : apiOnline === false ? "Offline" : "..."}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
