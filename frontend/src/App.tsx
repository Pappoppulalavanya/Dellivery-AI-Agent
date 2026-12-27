import { useCallback, useEffect, useState } from "react";
import {
  LayoutDashboard,
  Package,
  MessageSquare,
  ShieldCheck,
  Building2,
  Menu,
  X,
  Activity,
  FlaskConical,
  FileSearch,
} from "lucide-react";
import { api, getOperatorKey, setOperatorKey } from "./api";
import type { BrandConfig, DashboardMetrics, HealthStatus, LedgerOperation, Shipment } from "./types";
import { OverviewView } from "./components/OverviewView";
import { ShipmentsView } from "./components/ShipmentsView";
import { ChatView } from "./components/ChatView";
import { OperationsView } from "./components/OperationsView";
import { BrandsView } from "./components/BrandsView";
import { SimulatorView } from "./components/SimulatorView";
import { AuditView } from "./components/AuditView";
import { TimelineDrawer } from "./components/TimelineDrawer";

type Tab = "overview" | "shipments" | "chat" | "simulator" | "audit" | "operations" | "brands";

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [operations, setOperations] = useState<LedgerOperation[]>([]);
  const [brands, setBrands] = useState<BrandConfig[]>([]);
  const [filters, setFilters] = useState({
    search: "",
    reason_code: "",
    status: "",
    language: "",
    brand: "",
    outcome: "",
  });
  const [activeChatAwb, setActiveChatAwb] = useState<string | null>(null);
  const [timelineAwb, setTimelineAwb] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [actionMessage, setActionMessage] = useState("");
  const [apiError, setApiError] = useState("");
  const [opKey, setOpKey] = useState(() => getOperatorKey());

  const refreshAll = useCallback(async () => {
    try {
      const [h, m, s, o, b] = await Promise.all([
        api.health(),
        api.dashboard(),
        api.shipments(filters),
        api.operations(),
        api.brands(),
      ]);
      setHealth(h);
      setMetrics(m);
      setShipments(s.items);
      setOperations(o.items);
      setBrands(b.items);
      setApiError("");
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Backend API unreachable");
    }
  }, [filters]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  async function handleSync() {
    setSyncing(true);
    setActionMessage("");
    try {
      const res = await api.syncTms();
      if (res.error) {
        setActionMessage(`TMS sync error: ${res.error}`);
      } else {
        setActionMessage(`TMS sandbox sync started (${res.imported} imported so far). Refresh shortly as pages stream in.`);
      }
      await refreshAll();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "TMS sync failed");
    } finally {
      setSyncing(false);
    }
  }

  async function handleSeedDemo() {
    setSeeding(true);
    setActionMessage("");
    try {
      const res = await api.seedDemo(40);
      setActionMessage(`Loaded ${res.loaded} sample NDR event(s) from pilot pack (${res.created} new) in Demo Mode.`);
      await refreshAll();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Demo seed failed");
    } finally {
      setSeeding(false);
    }
  }

  function openChat(awb: string) {
    setActiveChatAwb(awb);
    setTab("chat");
    setSidebarOpen(false);
  }

  const navItems: Array<{ id: Tab; label: string; icon: typeof LayoutDashboard }> = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "shipments", label: "Shipments", icon: Package },
    { id: "chat", label: "Pilot Chat", icon: MessageSquare },
    { id: "simulator", label: "Simulator & Eval", icon: FlaskConical },
    { id: "audit", label: "Audit & Safety", icon: FileSearch },
    { id: "operations", label: "Write Ledger", icon: ShieldCheck },
    { id: "brands", label: "Brands", icon: Building2 },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
              D
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-900 leading-tight">Dellivery AI</div>
              <div className="text-[11px] text-slate-500">NDR Recovery Ops</div>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-slate-500">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map(({ id, label, icon: Icon }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                onClick={() => {
                  setTab(id);
                  setSidebarOpen(false);
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-indigo-600" : "text-slate-400"}`} />
                {label}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500 space-y-2">
          <div className="flex items-center gap-1.5 font-medium text-slate-700">
            <Activity className={`h-3.5 w-3.5 ${health?.status === "ok" ? "text-emerald-500" : "text-rose-500"}`} />
            API: {health?.status === "ok" ? "Connected" : "Offline"}
          </div>
          <div>TMS: {health?.tms_configured ? "Configured" : "Not configured"}</div>
          <div>AI: {health?.gemini_configured ? "Gemini + fallback" : "Deterministic fallback"}</div>
          <div className="pt-1 border-t border-slate-100">
            <label htmlFor="ops-key" className="block text-[10px] font-medium uppercase tracking-wide text-slate-500 mb-1">
              Operator Key (Demo / Ops)
            </label>
            <input
              id="ops-key"
              type="password"
              value={opKey}
              onChange={(e) => {
                setOpKey(e.target.value);
                setOperatorKey(e.target.value);
              }}
              placeholder="Paste X-Operator-Key"
              className="w-full rounded border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-700 focus:border-indigo-500 focus:outline-none"
            />
            <p className="mt-1 text-[10px] text-slate-400">
              {opKey
                ? "Key saved for this tab."
                : health?.public_demo_mode
                ? "Public demo active (Load Demo, Chat, Takeover & Eval open). Key needed for TMS Sync & Brand edits."
                : "Unlocks Sync, Takeover, Brands & Eval Lab."}
            </p>
          </div>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs lg:px-6">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden">
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm font-semibold text-slate-800 capitalize">{tab === "chat" ? "Simulated Pilot Chat" : tab}</span>
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span className="hidden sm:inline">COD Recovery Desk · IST</span>
            {metrics?.demo_mode && (
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-medium text-amber-800">Demo Data</span>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          {apiError && (
            <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
              Backend connection error: {apiError}. Start FastAPI on port 8000 (`uvicorn app.main:app --reload`).
            </div>
          )}

          {tab === "overview" && (
            <OverviewView
              metrics={metrics}
              health={health}
              syncing={syncing}
              seeding={seeding}
              actionMessage={actionMessage}
              onSync={handleSync}
              onSeedDemo={handleSeedDemo}
              onGoToShipments={() => setTab("shipments")}
            />
          )}
          {tab === "shipments" && (
            <ShipmentsView
              shipments={shipments}
              filters={filters}
              brands={brands.map((b) => b.name)}
              onFilterChange={(patch) => setFilters((prev) => ({ ...prev, ...patch }))}
              onOpenChat={openChat}
              onOpenTimeline={setTimelineAwb}
            />
          )}
          {tab === "chat" && (
            <ChatView
              shipments={shipments}
              activeAwb={activeChatAwb}
              onSelectAwb={setActiveChatAwb}
              onOpenTimeline={setTimelineAwb}
              onRefresh={refreshAll}
            />
          )}
          {tab === "simulator" && <SimulatorView />}
          {tab === "audit" && <AuditView onOpenTimeline={setTimelineAwb} />}
          {tab === "operations" && (
            <OperationsView operations={operations} onOpenTimeline={setTimelineAwb} />
          )}
          {tab === "brands" && <BrandsView brands={brands} onSaved={refreshAll} />}
        </main>
      </div>

      <TimelineDrawer awb={timelineAwb} onClose={() => setTimelineAwb(null)} onOpenChat={openChat} />
    </div>
  );
}
