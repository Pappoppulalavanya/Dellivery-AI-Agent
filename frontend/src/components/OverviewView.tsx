import { useState } from "react";
import {
  AlertTriangle,
  Database,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  Users,
  XCircle,
} from "lucide-react";
import type { DashboardMetrics, HealthStatus } from "../types";
import { Card, labelize } from "./ui";

interface Props {
  metrics: DashboardMetrics | null;
  health: HealthStatus | null;
  syncing: boolean;
  seeding: boolean;
  actionMessage: string;
  onSync: () => void;
  onSeedDemo: () => void;
  onGoToShipments: () => void;
}

function BreakdownBars({ title, data, color }: { title: string; data: Record<string, number>; color: string }) {
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <Card className="p-5">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {entries.length === 0 ? (
        <p className="mt-4 text-xs text-slate-500">No data recorded yet.</p>
      ) : (
        <div className="mt-4 space-y-3">
          {entries.slice(0, 6).map(([k, v]) => (
            <div key={k}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="font-medium text-slate-700">{labelize(k)}</span>
                <span className="font-semibold text-slate-900">{v}</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.round((v / max) * 100)}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function OverviewView({
  metrics,
  health,
  syncing,
  seeding,
  actionMessage,
  onSync,
  onSeedDemo,
  onGoToShipments,
}: Props) {
  const [rtoCostInr, setRtoCostInr] = useState(175);
  const kpis = metrics
    ? [
        { label: "Total NDR Shipments", value: metrics.total_ndr, sub: metrics.demo_mode ? "Includes demo/simulated rows" : "Live synced database", icon: Database },
        { label: "Customers Contacted", value: metrics.customers_contacted, sub: "Active or completed chats", icon: Users },
        { label: "Recovery Actions Booked", value: metrics.recovery_actions_booked ?? metrics.shipments_rescued, sub: `${metrics.recovery_breakdown?.reattempt_scheduled ?? 0} reattempt · ${metrics.recovery_breakdown?.address_updated ?? 0} addr · ${metrics.recovery_breakdown?.prepaid_link_requested ?? 0} prepaid`, icon: TrendingUp },
        { label: "Verified Deliveries", value: metrics.verified_deliveries ?? 0, sub: `${metrics.delivery_conversion_pct ?? 0}% confirmed DELIVERED`, icon: ShieldCheck },
        { label: "Human Escalations", value: metrics.handed_to_ops, sub: "Handed to ops / human takeover", icon: AlertTriangle },
        { label: "Confirmed RTOs", value: metrics.rto_confirmed, sub: `${metrics.opted_out} opted out (STOP)`, icon: XCircle },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header & actions */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Operations Overview</h1>
          <p className="text-sm text-slate-500">Live metrics calculated from the database — zero hardcoded numbers.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={onSeedDemo}
            disabled={seeding}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Database className="h-3.5 w-3.5" />
            {seeding ? "Loading..." : "Load Pilot Demo Data"}
          </button>
          <button
            onClick={onSync}
            disabled={syncing || !health?.tms_configured}
            title={!health?.tms_configured ? "Configure TMS_API_KEY in backend/.env" : "Poll paginated open NDRs from TMS"}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Syncing TMS..." : "Sync TMS Sandbox"}
          </button>
        </div>
      </div>

      {actionMessage && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800">
          {actionMessage}
        </div>
      )}

      {metrics?.demo_mode && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <span className="font-semibold">Demo Data Mode active:</span> Some records were loaded from the local pilot pack
            (<code className="rounded bg-amber-100 px-1">ndr_events.jsonl</code>, prefix <code>DLVSAMPLE</code>). Use{" "}
            <strong>Sync TMS Sandbox</strong> to pull live tenant NDRs.
          </div>
        </div>
      )}

      {!metrics || metrics.total_ndr === 0 ? (
        <Card className="p-10 text-center">
          <Database className="mx-auto mb-3 h-8 w-8 text-slate-300" />
          <h2 className="text-base font-semibold text-slate-900">No NDR shipments synced yet</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
            Click <strong>Sync TMS Sandbox</strong> to pull live NDR events from your configured sandbox tenant, or{" "}
            <strong>Load Pilot Demo Data</strong> to explore the dashboard offline.
          </p>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {kpis.map(({ label, value, sub, icon: Icon }) => (
              <Card key={label} className="p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">{label}</span>
                  <Icon className="h-4 w-4 text-indigo-500" />
                </div>
                <div className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{value}</div>
                <div className="mt-1 text-xs text-slate-500">{sub}</div>
              </Card>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <BreakdownBars title="By Failure Reason" data={metrics.by_reason} color="bg-indigo-500" />
            <BreakdownBars title="By Outcome" data={metrics.by_outcome} color="bg-emerald-500" />
            <BreakdownBars title="By Detected Language" data={metrics.by_language} color="bg-blue-500" />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Smart RTO Risk Priority</h3>
                <span className="text-xs text-slate-500">{metrics.pending_cases} pending · {metrics.failed_recoveries} failed/RTO</span>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-3 text-center">
                {[
                  { label: "High Risk", val: metrics.risk_distribution?.high ?? 0, cls: "bg-rose-50 text-rose-700" },
                  { label: "Medium Risk", val: metrics.risk_distribution?.medium ?? 0, cls: "bg-amber-50 text-amber-800" },
                  { label: "Low Risk", val: metrics.risk_distribution?.low ?? 0, cls: "bg-emerald-50 text-emerald-700" },
                ].map((c) => (
                  <div key={c.label} className={`rounded-lg p-3 ${c.cls}`}>
                    <div className="text-xl font-semibold">{c.val}</div>
                    <div className="text-[11px] font-medium">{c.label}</div>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                <span>Avg AI Confidence: <strong className="text-slate-900">{metrics.confidence_summary?.average != null ? `${Math.round(metrics.confidence_summary.average * 100)}%` : "—"}</strong></span>
                <span>Low-conf escalations: <strong className="text-slate-900">{metrics.confidence_summary?.low_confidence_count ?? 0}</strong></span>
              </div>
            </Card>

            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Freight Savings Calculator</h3>
                <span className="rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">Potential vs verified</span>
              </div>
              <div className="flex items-center justify-between text-xs text-slate-600">
                <label htmlFor="rto-cost">Two-way RTO freight cost per shipment</label>
                <span className="font-semibold text-slate-900">₹{rtoCostInr}</span>
              </div>
              <input
                id="rto-cost"
                type="range"
                min={150}
                max={200}
                step={5}
                value={rtoCostInr}
                onChange={(e) => setRtoCostInr(Number(e.target.value))}
                className="w-full accent-indigo-600"
              />
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 px-3 py-2.5">
                  <div className="text-[11px] text-indigo-800">Potential ({metrics.recovery_actions_booked ?? metrics.shipments_rescued} booked)</div>
                  <div className="text-lg font-semibold text-indigo-950">
                    ₹{((metrics.recovery_actions_booked ?? metrics.shipments_rescued) * rtoCostInr).toLocaleString("en-IN")}
                  </div>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2.5">
                  <div className="text-[11px] text-emerald-800">Verified ({metrics.verified_deliveries ?? 0} delivered)</div>
                  <div className="text-lg font-semibold text-emerald-900">
                    ₹{((metrics.verified_deliveries ?? 0) * rtoCostInr).toLocaleString("en-IN")}
                  </div>
                </div>
              </div>
            </Card>
          </div>

          <Card className="p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">TMS Write-Back Ledger</h3>
              <button onClick={onGoToShipments} className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
                Browse shipments →
              </button>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3 text-center sm:grid-cols-4">
              {[
                { label: "Succeeded", val: metrics.operations.succeeded, cls: "bg-emerald-50 text-emerald-700" },
                { label: "Pending", val: metrics.operations.pending, cls: "bg-blue-50 text-blue-700" },
                { label: "Uncertain", val: metrics.operations.uncertain, cls: "bg-amber-50 text-amber-800" },
                { label: "Failed", val: metrics.operations.failed, cls: "bg-rose-50 text-rose-700" },
              ].map((c) => (
                <div key={c.label} className={`rounded-lg p-3 ${c.cls}`}>
                  <div className="text-xl font-semibold">{c.val}</div>
                  <div className="text-[11px] font-medium">{c.label}</div>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
