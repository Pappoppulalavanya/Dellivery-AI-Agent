import { ShieldCheck } from "lucide-react";
import type { LedgerOperation } from "../types";
import { Card, StatusBadge, formatTime, labelize } from "./ui";

export function OperationsView({ operations, onOpenTimeline }: { operations: LedgerOperation[]; onOpenTimeline: (awb: string) => void }) {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Idempotent TMS Write Ledger</h1>
        <p className="text-sm text-slate-500">
          Every write-back carries a persisted UUID <code>Idempotency-Key</code>. Uncertain timeouts are reconciled before retrying.
        </p>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Idempotency Key</th>
                <th className="px-4 py-3">AWB</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Attempts</th>
                <th className="px-4 py-3">Note / Error</th>
                <th className="px-4 py-3">Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {operations.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                    <ShieldCheck className="mx-auto mb-2 h-6 w-6 text-slate-300" />
                    No TMS write operations recorded yet. Complete a customer confirmation in Pilot Chat to see it here.
                  </td>
                </tr>
              ) : (
                operations.map((op) => (
                  <tr key={op.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-600">{op.id}</td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => onOpenTimeline(op.awb)}
                        className="font-mono font-medium text-indigo-600 hover:underline"
                      >
                        {op.awb}
                      </button>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-800">{labelize(op.action)}</td>
                    <td className="px-4 py-3"><StatusBadge value={op.status} /></td>
                    <td className="px-4 py-3 text-slate-700">{op.attempts}</td>
                    <td className="px-4 py-3 text-slate-500">{op.last_error || "—"}</td>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatTime(op.updated_at)}</td>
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
