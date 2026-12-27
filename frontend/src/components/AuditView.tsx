import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { AuditLogItem } from "../types";
import { Card, StatusBadge, formatTime, labelize } from "./ui";

const EVENT_TYPES = [
  "",
  "intent_detected",
  "human_escalation",
  "human_takeover",
  "human_approved_decision",
  "human_rejected_decision",
  "tms_write_initiated",
  "tms_write_confirmed",
  "tms_write_failed",
  "tms_write_uncertain",
  "reminder_sent",
];

export function AuditView({ onOpenTimeline }: { onOpenTimeline: (awb: string) => void }) {
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api
      .auditLogs(filter)
      .then((res) => {
        if (alive) setItems(res.items);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [filter]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Safety & Audit Logs</h1>
          <p className="text-sm text-slate-500">Persistent, PII-redacted trail of AI intents, safety overrides, HITL decisions, and TMS writes.</p>
        </div>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
        >
          {EVENT_TYPES.map((t) => (
            <option key={t || "all"} value={t}>
              {t ? labelize(t) : "All Events"}
            </option>
          ))}
        </select>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">AWB</th>
                <th className="px-4 py-3">Brand</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Details (PII Masked)</th>
                <th className="px-4 py-3">Operation ID</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading audit events...</td></tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">
                    <ShieldCheck className="mx-auto mb-2 h-6 w-6 text-slate-300" />
                    No audit events recorded yet. Interact with a shipment in Pilot Chat to populate this log.
                  </td>
                </tr>
              ) : (
                items.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 whitespace-nowrap text-slate-500">{formatTime(ev.created_at)}</td>
                    <td className="px-4 py-3">
                      <button onClick={() => onOpenTimeline(ev.awb)} className="font-mono font-medium text-indigo-600 hover:underline">
                        {ev.awb}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{ev.brand}</td>
                    <td className="px-4 py-3"><StatusBadge value={ev.event_type} /></td>
                    <td className="px-4 py-3 text-slate-600">{ev.detail || "—"}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-400">{ev.operation_id ? `${ev.operation_id.slice(0, 12)}…` : "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
