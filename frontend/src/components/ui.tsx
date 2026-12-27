import React from "react";

const TONES: Record<string, string> = {
  reattempt: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  address_update: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  prepaid: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  succeeded: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  rto: "bg-rose-50 text-rose-700 ring-rose-600/20",
  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  opt_out: "bg-slate-100 text-slate-700 ring-slate-600/20",
  opted_out: "bg-slate-100 text-slate-700 ring-slate-600/20",
  close_politely: "bg-amber-50 text-amber-800 ring-amber-600/20",
  no_reply: "bg-amber-50 text-amber-800 ring-amber-600/20",
  handed_to_ops: "bg-amber-50 text-amber-800 ring-amber-600/20",
  uncertain: "bg-amber-50 text-amber-800 ring-amber-600/20",
  pending: "bg-blue-50 text-blue-700 ring-blue-600/20",
  awaiting_confirmation: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  closed: "bg-slate-100 text-slate-700 ring-slate-500/20",
  open: "bg-blue-50 text-blue-700 ring-blue-600/20",
  human: "bg-amber-50 text-amber-800 ring-amber-600/20",
  ai: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
};

export function labelize(value: string | null | undefined): string {
  if (!value) return "—";
  return value.replace(/_/g, " ").replace(/\b\w/g, (c: string) => c.toUpperCase());
}

export function StatusBadge({ value }: { value: string | null | undefined }) {
  const key = (value || "open").toLowerCase();
  const cls = TONES[key] || "bg-slate-100 text-slate-700 ring-slate-500/20";
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}>
      {labelize(value)}
    </span>
  );
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function formatClock(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white shadow-xs ${className}`}>
      {children}
    </div>
  );
}
