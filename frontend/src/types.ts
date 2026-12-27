export interface HealthStatus {
  status: string;
  service: string;
  tms_configured: boolean;
  llm_provider: string;
  gemini_configured: boolean;
  eval_api_enabled: boolean;
  public_demo_mode?: boolean;
  database: string;
}

export interface DashboardMetrics {
  total_ndr: number;
  customers_contacted: number;
  conversations_resolved: number;
  recovery_actions_booked: number;
  recovery_breakdown: {
    reattempt_scheduled: number;
    address_updated: number;
    prepaid_link_requested: number;
  };
  verified_deliveries: number;
  shipments_rescued: number;
  rto_confirmed: number;
  opted_out: number;
  handed_to_ops: number;
  rescue_rate_pct: number;
  delivery_conversion_pct: number;
  avg_resolution_minutes: number;
  median_resolution_minutes: number;
  estimated_rto_savings_inr: number;
  llm_cost: {
    label: string;
    total_input_tokens: number;
    total_output_tokens: number;
    total_estimated_cost_inr: number;
    estimated_cost_per_rescue_inr: number;
    provider_calls: Record<string, number>;
  };
  operations: {
    total: number;
    pending: number;
    succeeded: number;
    failed: number;
    uncertain: number;
  };
  by_reason: Record<string, number>;
  by_language: Record<string, number>;
  by_outcome: Record<string, number>;
  by_brand: Record<string, number>;
  demo_mode: boolean;
  risk_distribution: { high: number; medium: number; low: number };
  confidence_summary: { average: number | null; low_confidence_count: number; scored_conversations: number };
  pending_cases: number;
  failed_recoveries: number;
}

export interface Shipment {
  id: number;
  awb: string;
  ndr_id: string;
  brand: string;
  reason_code: string;
  courier_remark: string;
  attempt_no: number;
  attempted_at: string | null;
  payment_mode: string;
  cod_amount: number;
  customer_name: string;
  customer_phone_masked: string;
  city: string;
  pincode: string;
  tms_status: string;
  next_attempt_date: string | null;
  next_attempt_slot: string | null;
  payment_link: string | null;
  opted_out: boolean;
  outcome: string;
  conversation_id: string | null;
  conversation_state: string;
  language: string;
  owner: "ai" | "human";
  workflow: string | null;
  reminder_count: number;
  updated_at: string;
  is_demo: boolean;
  rto_risk_score?: number;
  rto_risk_level?: "low" | "medium" | "high";
  rto_risk_factors?: string[];
  last_confidence?: number | null;
  last_intent?: string | null;
  last_provider?: string | null;
  pending_action?: string | null;
  address?: {
    line1: string;
    landmark: string;
    city: string;
    state: string;
    pincode: string;
  };
  items?: Array<{ sku: string; name: string; qty: number }>;
}

export interface ChatMessage {
  id: number;
  role: "agent" | "customer" | "human_agent" | "system";
  text: string;
  language: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  awb: string;
  state: string;
  language: string;
  owner: "ai" | "human";
  workflow: string;
  outcome: string;
  reminder_count: number;
  pending_action: string | null;
  draft: Record<string, string>;
  last_confidence?: number | null;
  last_intent?: string | null;
  last_provider?: string | null;
  fallback_reason?: string | null;
  escalation_reason?: string | null;
  last_reason?: string | null;
  last_preference?: string | null;
  rto_risk?: { score: number; level: string; factors: string[] };
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  shipment: Shipment;
  messages: ChatMessage[];
}

export interface TimelineEvent {
  id: number;
  event_type: string;
  detail: string;
  operation_id: string | null;
  conversation_id: string | null;
  created_at: string;
}

export interface LedgerOperation {
  id: string;
  awb: string;
  action: string;
  status: string;
  attempts: number;
  last_error: string;
  payload: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface BrandConfig {
  id?: number;
  name: string;
  tone: string;
  languages: string[];
  allowed_actions: string[];
  reminder_limit: number;
  reminder_after_minutes: number;
  safety_note: string;
}

export interface SimulatorResult {
  language: string;
  language_confident: boolean;
  intent: string;
  confidence: number | null;
  needs_escalation: boolean;
  entities: {
    day_offset: number | null;
    slot: string | null;
    line1: string | null;
    landmark: string | null;
    pincode: string | null;
    reason: string | null;
    preference: string | null;
  };
  safety_flags: string[];
  redacted_prompt_preview: string;
  proposed_action: string;
  provider: string;
  model: string;
  fallback_reason: string | null;
  comparison?: {
    ai: {
      provider: string;
      model: string;
      language: string;
      intent: string;
      confidence: number | null;
      fallback_reason: string | null;
    };
    deterministic: {
      provider: string;
      model: string;
      language: string;
      intent: string;
      confidence: number | null;
    };
    intent_match: boolean;
    language_match: boolean;
  };
}

export interface AuditLogItem {
  id: number;
  awb: string;
  brand: string;
  event_type: string;
  detail: string;
  operation_id: string | null;
  conversation_id: string | null;
  created_at: string;
}

export interface EvalLabReport {
  samples: number;
  correct: number;
  outcome_accuracy: number;
  language_match_rate: number;
  script_match_rate: number;
  entity_extraction_accuracy: number | null;
  entity_extraction_scored?: number;
  entity_extraction_matched?: number;
  opt_out_recall: number | null;
  false_action_rate: number;
  invalid_action_attempts: number;
  completion_rate: number;
  recovery_action_rate_pct?: number;
  recovery_actions_booked_in_eval?: number;
  actual_rto_reduction_pct: number | null;
  actual_rto_reduction_note?: string;
  rescued_in_eval: number;
  failure_count: number;
  failures: Array<{ id: string; expected: string; actual: string; detail: string; language: string }>;
  deterministic_results?: {
    executed: boolean;
    provider: string;
    model: string;
    intent_outcome_accuracy: number;
    entity_extraction_accuracy: number | null;
    entity_extraction_scored: number;
    entity_extraction_matched: number;
    language_accuracy: number | null;
    invalid_action_attempts: number;
    completion_rate: number;
  };
  gemini_results?: {
    executed: boolean;
    provider: string;
    model: string;
    status: string;
    note: string;
  };
}
