import { useEffect, useState } from "react";
import { X, Clock, Package, MapPin, CreditCard, ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { LedgerOperation, Shipment, TimelineEvent } from "../types";
import { StatusBadge, formatTime, labelize } from "./ui";

interface Props {
  awb: string | null;
  onClose: () => void;
  onOpenChat: (awb: string) => void;
}

export function TimelineDrawer({ awb, onClose, onOpenChat }: Props) {
  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [ops, setOps] = useState<LedgerOperation[]>([]);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!awb) return;
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([api.shipmentDetail(awb), api.timeline(awb)])
      .then(([detail, tl]) => {
        if (!active) return;
        setShipment(detail.shipment);
        setOps(detail.operations);
        setEvents(tl.events);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load shipment");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [awb]);

  if (!awb) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Shipment Timeline & Ledger</p>
            <h2 className="text-lg font-semibold text-slate-900">{awb}</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close drawer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6">
          {loading && <p className="text-sm text-slate-500">Loading shipment details...</p>}
          {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}

          {shipment && !loading && (
            <>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{shipment.customer_name || "Customer"}</div>
                    <div className="text-xs text-slate-500">Phone: {shipment.customer_phone_masked} · Brand: {shipment.brand}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={shipment.outcome} />
                    <StatusBadge value={shipment.tms_status} />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-2.5 pt-2 text-xs text-slate-700 sm:grid-cols-2">
                  <div className="flex items-start gap-2">
                    <Package className="mt-0.5 h-3.5 w-3.5 text-slate-400" />
                    <div>
                      <div className="font-medium text-slate-900">Failure Reason</div>
                      <div>{labelize(shipment.reason_code)}</div>
                      {shipment.courier_remark && <div className="text-slate-500">{shipment.courier_remark}</div>}
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 text-slate-400" />
                    <div>
                      <div className="font-medium text-slate-900">Address</div>
                      <div>{shipment.address?.line1 || "—"}</div>
                      {shipment.address?.landmark && <div className="text-slate-500">Landmark: {shipment.address.landmark}</div>}
                      <div>{shipment.city} — {shipment.pincode}</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <CreditCard className="mt-0.5 h-3.5 w-3.5 text-slate-400" />
                    <div>
                      <div className="font-medium text-slate-900">Payment</div>
                      <div>{shipment.payment_mode} · ₹{shipment.cod_amount}</div>
                      {shipment.payment_link && (
                        <div className="truncate text-indigo-600" title={shipment.payment_link}>{shipment.payment_link}</div>
                      )}
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <Clock className="mt-0.5 h-3.5 w-3.5 text-slate-400" />
                    <div>
                      <div className="font-medium text-slate-900">Next Attempt</div>
                      <div>
                        {shipment.next_attempt_date
                          ? `${shipment.next_attempt_date} (${labelize(shipment.next_attempt_slot)})`
                          : "Not scheduled"}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    onClick={() => {
                      onOpenChat(shipment.awb);
                      onClose();
                    }}
                    className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
                  >
                    Open Pilot Chat
                  </button>
                </div>
              </div>

              <div>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <ShieldCheck className="h-4 w-4 text-indigo-600" />
                  Idempotent TMS Operations ({ops.length})
                </h3>
                {ops.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-slate-200 px-4 py-3 text-xs text-slate-500">
                    No TMS write-backs attempted yet for this shipment.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {ops.map((op) => (
                      <div key={op.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">{labelize(op.action)}</span>
                          <StatusBadge value={op.status} />
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-slate-500">Key: {op.id}</div>
                        <div className="mt-1 text-slate-600">Attempts: {op.attempts} {op.last_error ? `· Note: ${op.last_error}` : ""}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3 className="mb-3 text-sm font-semibold text-slate-900">Persistent Event Timeline ({events.length})</h3>
                {events.length === 0 ? (
                  <p className="text-xs text-slate-500">No timeline events recorded.</p>
                ) : (
                  <ol className="relative ml-2 border-l border-slate-200 space-y-4 pl-5">
                    {events.map((ev) => {
                      const t = ev.event_type.toLowerCase();
                      const dotCls =
                        t.includes("fail") || t.includes("reject") || t.includes("error")
                          ? "bg-rose-500"
                          : t.includes("confirm") || t.includes("succeed") || t.includes("approved")
                          ? "bg-emerald-500"
                          : t.includes("uncertain") || t.includes("escalat") || t.includes("takeover") || t.includes("initiated")
                          ? "bg-amber-500"
                          : "bg-indigo-500";
                      return (
                        <li key={ev.id} className="relative">
                          <span className={`absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full border-2 border-white ${dotCls}`} />
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-xs font-semibold text-slate-900">{labelize(ev.event_type)}</span>
                            <span className="text-[11px] text-slate-400">{formatTime(ev.created_at)}</span>
                          </div>
                          {ev.detail && <p className="mt-0.5 text-xs text-slate-600">{ev.detail}</p>}
                          {ev.operation_id && (
                            <p className="mt-0.5 font-mono text-[10px] text-slate-400">op: {ev.operation_id}</p>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
