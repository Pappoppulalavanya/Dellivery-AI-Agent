import type {
  AuditLogItem,
  BrandConfig,
  ChatMessage,
  Conversation,
  DashboardMetrics,
  EvalLabReport,
  HealthStatus,
  LedgerOperation,
  Shipment,
  SimulatorResult,
  TimelineEvent,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const OPS_KEY_STORAGE = "dellivery_operator_key";

export function getOperatorKey(): string {
  try {
    return window.sessionStorage.getItem(OPS_KEY_STORAGE) || "";
  } catch {
    return "";
  }
}

export function setOperatorKey(key: string): void {
  try {
    if (key.trim()) window.sessionStorage.setItem(OPS_KEY_STORAGE, key.trim());
    else window.sessionStorage.removeItem(OPS_KEY_STORAGE);
  } catch {
    // ignore storage errors in restricted contexts
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const opKey = getOperatorKey();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((init?.headers as Record<string, string>) || {}),
  };
  if (opKey) {
    headers["X-Operator-Key"] = opKey;
  }
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) msg = String(body.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

// Cache brand names -> numeric IDs returned by GET /api/brands for PATCH /api/brands/{id}
const brandIdByName = new Map<string, number>();

function mapShipmentSummary(raw: Record<string, any>): Shipment {
  return {
    id: Number(raw.id || 0),
    awb: String(raw.awb || ""),
    ndr_id: String(raw.ndr_id || ""),
    brand: String(raw.brand || ""),
    reason_code: String(raw.reason_code || ""),
    courier_remark: String(raw.courier_remark || ""),
    attempt_no: Number(raw.attempt_no || 1),
    attempted_at: raw.attempted_at || null,
    payment_mode: String(raw.payment_mode || "COD"),
    cod_amount: Number(raw.cod_amount || 0),
    customer_name: String(raw.customer_name || ""),
    customer_phone_masked: String(raw.customer_phone_masked || raw.phone_masked || "—"),
    city: String(raw.city || raw.address?.city || ""),
    pincode: String(raw.pincode || raw.address?.pincode || ""),
    tms_status: String(raw.tms_status || "NDR"),
    next_attempt_date: raw.next_attempt_date || null,
    next_attempt_slot: raw.next_attempt_slot || null,
    payment_link: raw.payment_link || null,
    opted_out: Boolean(raw.opted_out),
    outcome: String(raw.outcome || "open"),
    conversation_id: raw.conversation_id || raw.conversation?.id || null,
    conversation_state: String(raw.conversation_state || raw.conversation_status || raw.conversation?.state || "not_started"),
    language: String(raw.language || raw.conversation?.language || "en"),
    owner: (raw.owner || raw.conversation?.owner || "ai") as "ai" | "human",
    workflow: raw.workflow || raw.conversation?.workflow || null,
    reminder_count: Number(raw.reminder_count ?? raw.conversation?.reminder_count ?? 0),
    updated_at: String(raw.updated_at || new Date().toISOString()),
    is_demo: Boolean(raw.is_demo ?? String(raw.awb || "").startsWith("DLVSAMPLE")),
    rto_risk_score: raw.rto_risk_score != null ? Number(raw.rto_risk_score) : undefined,
    rto_risk_level: raw.rto_risk_level || undefined,
    rto_risk_factors: raw.rto_risk_factors || undefined,
    last_confidence: raw.last_confidence != null ? Number(raw.last_confidence) : null,
    last_intent: raw.last_intent || null,
    last_provider: raw.last_provider || null,
    pending_action: raw.pending_action || null,
    address: raw.address,
    items: raw.items,
  };
}

function mapRole(role: string): ChatMessage["role"] {
  if (role === "human" || role === "human_agent") return "human_agent";
  if (role === "customer") return "customer";
  if (role === "system") return "system";
  return "agent";
}

async function fetchConversationFull(convId: string): Promise<Conversation> {
  const c = await req<Record<string, any>>(`/api/conversations/${encodeURIComponent(convId)}`);
  const detail = await req<Record<string, any>>(`/api/shipments/${encodeURIComponent(c.awb)}`);
  const shipment = mapShipmentSummary(detail);
  return {
    id: String(c.id),
    awb: String(c.awb),
    state: String(c.state || "awaiting_reply"),
    language: String(c.language || "en"),
    owner: (c.owner === "human" ? "human" : "ai") as "ai" | "human",
    workflow: String(c.workflow || ""),
    outcome: String(c.outcome || "open"),
    reminder_count: Number(detail.conversation?.reminder_count ?? 0),
    pending_action: c.pending_action || null,
    draft: {},
    last_confidence: c.last_confidence != null ? Number(c.last_confidence) : null,
    last_intent: c.last_intent || null,
    last_provider: c.last_provider || null,
    fallback_reason: c.fallback_reason || null,
    escalation_reason: c.escalation_reason || null,
    last_reason: c.last_reason || null,
    last_preference: c.last_preference || null,
    rto_risk: c.rto_risk || undefined,
    created_at: String(c.messages?.[0]?.created_at || new Date().toISOString()),
    updated_at: String(c.messages?.[c.messages.length - 1]?.created_at || new Date().toISOString()),
    closed_at: null,
    shipment,
    messages: (c.messages || []).map((m: Record<string, any>) => ({
      id: Number(m.id || 0),
      role: mapRole(String(m.role || "agent")),
      text: String(m.text || ""),
      language: String(m.language || c.language || "en"),
      created_at: String(m.created_at || new Date().toISOString()),
    })),
  };
}

export const api = {
  health: async (): Promise<HealthStatus> => {
    const h = await req<Record<string, any>>("/api/health");
    return {
      status: String(h.status || "ok"),
      service: String(h.service || "dellivery-recovery-agent"),
      tms_configured: Boolean(h.tms_configured),
      llm_provider: String(h.llm_provider || "deterministic"),
      gemini_configured: Boolean(h.gemini_configured ?? h.llm_provider === "gemini"),
      eval_api_enabled: Boolean(h.eval_api_enabled ?? h.eval_api),
      public_demo_mode: Boolean(h.public_demo_mode),
      database: String(h.database === "ok" ? "sqlite" : h.database || "sqlite"),
    };
  },

  dashboard: async (): Promise<DashboardMetrics> => {
    const [d, shRes, opRes] = await Promise.all([
      req<Record<string, any>>("/api/dashboard"),
      req<{ shipments?: Record<string, any>[]; items?: Record<string, any>[] }>("/api/shipments"),
      req<{ items: LedgerOperation[] }>("/api/operations").catch(() => ({ items: [] })),
    ]);

    const rows = (shRes.shipments || shRes.items || []).map(mapShipmentSummary);
    const ops = opRes.items || [];
    const byReason: Record<string, number> = {};
    const byLanguage: Record<string, number> = {};
    const byOutcome: Record<string, number> = {};
    const byBrand: Record<string, number> = {};
    let optedOut = 0;
    let handedToOps = 0;

    for (const s of rows) {
      byReason[s.reason_code || "UNKNOWN"] = (byReason[s.reason_code || "UNKNOWN"] || 0) + 1;
      byBrand[s.brand || "Unknown"] = (byBrand[s.brand || "Unknown"] || 0) + 1;
      byOutcome[s.outcome || "open"] = (byOutcome[s.outcome || "open"] || 0) + 1;
      if (s.conversation_id) {
        byLanguage[s.language || "en"] = (byLanguage[s.language || "en"] || 0) + 1;
      }
      if (s.opted_out || s.outcome === "opt_out") optedOut += 1;
      if (s.conversation_state === "handed_to_ops" || s.owner === "human") handedToOps += 1;
    }

    const opCounts = { total: ops.length, pending: 0, succeeded: 0, failed: 0, uncertain: 0 };
    for (const op of ops) {
      if (op.status === "pending") opCounts.pending += 1;
      else if (op.status === "succeeded") opCounts.succeeded += 1;
      else if (op.status === "failed") opCounts.failed += 1;
      else if (op.status === "uncertain") opCounts.uncertain += 1;
    }

    const rescued = Number(d.recovery_actions_booked ?? d.shipments_rescued ?? 0);
    const verifiedDeliveries = Number(d.verified_deliveries ?? 0);
    const totalCost = Number(d.estimated_model_cost_inr || 0);
    const avgSec = d.average_resolution_seconds != null ? Number(d.average_resolution_seconds) : 0;

    return {
      total_ndr: Number(d.total_ndr || 0),
      customers_contacted: Number(d.customers_contacted || 0),
      conversations_resolved: Number(d.conversations_resolved || 0),
      recovery_actions_booked: rescued,
      recovery_breakdown: d.recovery_breakdown || {
        reattempt_scheduled: 0,
        address_updated: 0,
        prepaid_link_requested: 0,
      },
      verified_deliveries: verifiedDeliveries,
      shipments_rescued: rescued,
      rto_confirmed: Number(d.rto_confirmed || 0),
      opted_out: optedOut,
      handed_to_ops: handedToOps,
      rescue_rate_pct: Number(d.rescue_percentage ?? d.rescue_rate_pct ?? 0),
      delivery_conversion_pct: Number(d.delivery_conversion_pct ?? 0),
      avg_resolution_minutes: Number((avgSec / 60).toFixed(1)),
      median_resolution_minutes: Number((avgSec / 60).toFixed(1)),
      estimated_rto_savings_inr: rescued * 175,
      llm_cost: {
        label: "Estimated from configured token pricing (not a bill)",
        total_input_tokens: Number(d.model_input_tokens || 0),
        total_output_tokens: Number(d.model_output_tokens || 0),
        total_estimated_cost_inr: totalCost,
        estimated_cost_per_rescue_inr: rescued ? Number((totalCost / rescued).toFixed(4)) : 0,
        provider_calls: {},
      },
      operations: opCounts,
      by_reason: d.by_reason || byReason,
      by_language: d.by_language || byLanguage,
      by_outcome: d.by_outcome || byOutcome,
      by_brand: d.by_brand || byBrand,
      demo_mode: Boolean(d.demo_mode ?? rows.some((s) => s.is_demo)),
      risk_distribution: d.risk_distribution || { high: 0, medium: 0, low: 0 },
      confidence_summary: d.confidence_summary || { average: null, low_confidence_count: 0, scored_conversations: 0 },
      pending_cases: Number(d.pending_cases || 0),
      failed_recoveries: Number(d.failed_recoveries || 0),
    };
  },

  shipments: async (params: Record<string, string>) => {
    const query: Record<string, string> = {};
    if (params.reason_code) query.reason = params.reason_code;
    if (params.status && params.status !== "not_started") query.status = params.status;
    if (params.language) query.language = params.language;
    if (params.brand) query.brand = params.brand;
    if (params.outcome) query.outcome = params.outcome;

    const qs = new URLSearchParams(query).toString();
    const res = await req<{ shipments?: Record<string, any>[]; items?: Record<string, any>[] }>(
      `/api/shipments${qs ? `?${qs}` : ""}`
    );
    let items = (res.shipments || res.items || []).map(mapShipmentSummary);

    if (params.status === "not_started") {
      items = items.filter((s) => s.conversation_state === "not_started");
    }
    if (params.search?.trim()) {
      const q = params.search.trim().toLowerCase();
      items = items.filter(
        (s) =>
          s.awb.toLowerCase().includes(q) ||
          s.customer_name.toLowerCase().includes(q) ||
          s.city.toLowerCase().includes(q)
      );
    }
    return { items, total: items.length };
  },

  shipmentDetail: async (awb: string) => {
    const [detail, opsRes] = await Promise.all([
      req<Record<string, any>>(`/api/shipments/${encodeURIComponent(awb)}`),
      req<{ items: LedgerOperation[] }>("/api/operations").catch(() => ({ items: [] })),
    ]);
    return {
      shipment: mapShipmentSummary(detail),
      operations: (opsRes.items || []).filter((o) => o.awb === awb),
    };
  },

  timeline: async (awb: string) => {
    const detail = await req<Record<string, any>>(`/api/shipments/${encodeURIComponent(awb)}`);
    return {
      awb,
      events: (detail.timeline || []) as TimelineEvent[],
    };
  },

  startConversation: async (awb: string) => {
    const res = await req<{ conversation_id: string }>(`/api/shipments/${encodeURIComponent(awb)}/conversations`, {
      method: "POST",
    });
    const conversation = await fetchConversationFull(res.conversation_id);
    return { created: true, conversation };
  },

  getConversation: (id: string) => fetchConversationFull(id),

  sendCustomerMessage: async (id: string, text: string) => {
    await req(`/api/conversations/${encodeURIComponent(id)}/messages?author=customer`, {
      method: "POST",
      body: JSON.stringify({ text }),
    });
    return fetchConversationFull(id);
  },

  sendReminder: async (id: string) => {
    const res = await req<{ sent: boolean; closed_no_reply: boolean }>(
      `/api/conversations/${encodeURIComponent(id)}/reminder`,
      { method: "POST" }
    );
    const conversation = await fetchConversationFull(id);
    return { ...res, conversation };
  },

  takeover: async (id: string) => {
    await req(`/api/conversations/${encodeURIComponent(id)}/takeover`, { method: "POST" });
    return fetchConversationFull(id);
  },

  returnToAi: async (id: string) => {
    await req(`/api/conversations/${encodeURIComponent(id)}/release`, { method: "POST" });
    return fetchConversationFull(id);
  },

  humanReply: async (id: string, text: string) => {
    await req(`/api/conversations/${encodeURIComponent(id)}/messages?author=human`, {
      method: "POST",
      body: JSON.stringify({ text }),
    });
    return fetchConversationFull(id);
  },

  operations: () => req<{ items: LedgerOperation[] }>("/api/operations"),

  brands: async () => {
    const res = await req<{ safety?: string; brands?: BrandConfig[]; items?: BrandConfig[] }>("/api/brands");
    const list = (res.brands || res.items || []).map((b) => {
      if (b.id != null) brandIdByName.set(b.name, b.id);
      return {
        ...b,
        safety_note:
          res.safety ||
          "Global safety rules are not configurable. Opt-out, PII redaction, and the ban on discounts stay on.",
      };
    });
    return { items: list };
  },

  updateBrand: async (name: string, payload: Partial<BrandConfig>) => {
    let id = brandIdByName.get(name);
    if (id == null) {
      await api.brands();
      id = brandIdByName.get(name);
    }
    if (id == null) throw new Error(`Brand ID not found for ${name}`);
    await req(`/api/brands/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    const updated = await api.brands();
    const match = updated.items.find((b) => b.name === name);
    if (!match) throw new Error(`Updated brand ${name} not found`);
    return match;
  },

  syncTms: async () => {
    const res = await req<{ running: boolean; imported: number; error: string }>("/api/sync", {
      method: "POST",
    });
    return {
      running: res.running,
      imported: res.imported,
      error: res.error,
    };
  },

  seedDemo: (limit = 40) =>
    req<{ loaded: number; created: number; source: string }>("/api/demo/seed", {
      method: "POST",
      body: JSON.stringify({ limit }),
    }),

  humanDecision: async (id: string, decision: "approve" | "reject") => {
    await req(`/api/conversations/${encodeURIComponent(id)}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    return fetchConversationFull(id);
  },

  simulatorAnalyze: (text: string, workflow = "unreachable", use_llm = true) =>
    req<SimulatorResult>("/api/simulator/analyze", {
      method: "POST",
      body: JSON.stringify({ text, workflow, use_llm }),
    }),

  auditLogs: (event_type = "") => {
    const qs = event_type ? `?event_type=${encodeURIComponent(event_type)}` : "";
    return req<{ items: AuditLogItem[] }>(`/api/audit${qs}`);
  },

  runEvalLab: (limit = 300) =>
    req<EvalLabReport>("/api/eval/run", {
      method: "POST",
      body: JSON.stringify({ limit }),
    }),
};
