import { MessageSquare, Search, Clock } from "lucide-react";
import type { Shipment } from "../types";
import { Card, StatusBadge, formatTime, labelize } from "./ui";

interface Props {
  shipments: Shipment[];
  filters: {
    search: string;
    reason_code: string;
    status: string;
    language: string;
    brand: string;
    outcome: string;
  };
  brands: string[];
  onFilterChange: (patch: Partial<Props["filters"]>) => void;
  onOpenChat: (awb: string) => void;
  onOpenTimeline: (awb: string) => void;
}

export function ShipmentsView({ shipments, filters, brands, onFilterChange, onOpenChat, onOpenTimeline }: Props) {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">NDR Shipments Queue</h1>
        <p className="text-sm text-slate-500">Filter by reason, status, language, brand, or outcome. Phone numbers are masked.</p>
      </div>

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={filters.search}
              onChange={(e) => onFilterChange({ search: e.target.value })}
              placeholder="Search AWB, customer, or city..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>

          <select
            value={filters.reason_code}
            onChange={(e) => onFilterChange({ reason_code: e.target.value })}
            className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Reasons</option>
            <option value="CUSTOMER_NOT_REACHABLE">Customer Not Reachable</option>
            <option value="ADDRESS_ISSUE">Address Issue</option>
            <option value="FUTURE_DELIVERY_REQUESTED">Future Delivery Requested</option>
            <option value="CUSTOMER_REFUSED">Customer Refused</option>
            <option value="COD_NOT_READY">COD Not Ready</option>
          </select>

          <select
            value={filters.status}
            onChange={(e) => onFilterChange({ status: e.target.value })}
            className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="not_started">Not Started</option>
            <option value="awaiting_reply">Awaiting Reply</option>
            <option value="awaiting_slot">Awaiting Slot</option>
            <option value="awaiting_address">Awaiting Address</option>
            <option value="awaiting_pincode">Awaiting Pincode</option>
            <option value="awaiting_confirmation">Awaiting Confirmation</option>
            <option value="handed_to_ops">Handed to Ops</option>
            <option value="opted_out">Opted Out</option>
            <option value="closed">Closed</option>
          </select>

          <select
            value={filters.language}
            onChange={(e) => onFilterChange({ language: e.target.value })}
            className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Languages</option>
            <option value="en">English</option>
            <option value="hi">Hindi</option>
            <option value="hinglish">Hinglish</option>
            <option value="ta">Tamil</option>
          </select>

          <select
            value={filters.brand}
            onChange={(e) => onFilterChange({ brand: e.target.value })}
            className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Brands</option>
            {brands.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <select
              value={filters.outcome}
              onChange={(e) => onFilterChange({ outcome: e.target.value })}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All Outcomes</option>
              <option value="open">Open</option>
              <option value="reattempt">Reattempt</option>
              <option value="address_update">Address Update</option>
              <option value="prepaid">Prepaid</option>
              <option value="rto">RTO</option>
              <option value="opt_out">Opt Out</option>
              <option value="close_politely">Close Politely</option>
              <option value="no_reply">No Reply</option>
            </select>
            <span className="text-xs text-slate-500">{shipments.length} matching shipment(s)</span>
          </div>
          <button
            onClick={() => onFilterChange({ search: "", reason_code: "", status: "", language: "", brand: "", outcome: "" })}
            className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
          >
            Reset filters
          </button>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">AWB</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Brand</th>
                <th className="px-4 py-3">Failure Reason</th>
                <th className="px-4 py-3">Lang</th>
                <th className="px-4 py-3">RTO Risk</th>
                <th className="px-4 py-3">AI Conf.</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Updated</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {shipments.length === 0 ? (
                <tr>
                  <td colSpan={11} className="px-4 py-10 text-center text-sm text-slate-500">
                    No shipments match the selected filters.
                  </td>
                </tr>
              ) : (
                shipments.map((s) => (
                  <tr key={s.awb} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-mono font-medium text-slate-900">
                      {s.awb}
                      {s.is_demo && <span className="ml-1.5 rounded bg-amber-100 px-1 py-0.5 font-sans text-[10px] text-amber-800">Demo</span>}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{s.customer_name || "—"}</div>
                      <div className="font-mono text-[11px] text-slate-500">{s.customer_phone_masked}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{s.brand}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-800">{labelize(s.reason_code)}</div>
                      {s.courier_remark && <div className="max-w-[200px] truncate text-[11px] text-slate-500">{s.courier_remark}</div>}
                    </td>
                    <td className="px-4 py-3 uppercase text-slate-600">{s.language}</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {s.rto_risk_level ? (
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            s.rto_risk_level === "high"
                              ? "bg-rose-50 text-rose-700"
                              : s.rto_risk_level === "medium"
                              ? "bg-amber-50 text-amber-800"
                              : "bg-emerald-50 text-emerald-700"
                          }`}
                        >
                          {s.rto_risk_level.toUpperCase()} {s.rto_risk_score}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-600 whitespace-nowrap">
                      {s.last_confidence != null ? `${Math.round(s.last_confidence * 100)}%` : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col items-start gap-1">
                        <StatusBadge value={s.conversation_state} />
                        {s.owner === "human" && <span className="text-[10px] font-medium text-amber-700">Human takeover</span>}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={s.outcome} />
                    </td>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatTime(s.updated_at)}</td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => onOpenChat(s.awb)}
                          className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2.5 py-1.5 font-medium text-indigo-700 hover:bg-indigo-100"
                        >
                          <MessageSquare className="h-3.5 w-3.5" /> Chat
                        </button>
                        <button
                          onClick={() => onOpenTimeline(s.awb)}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
                        >
                          <Clock className="h-3.5 w-3.5" /> Timeline
                        </button>
                      </div>
                    </td>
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
