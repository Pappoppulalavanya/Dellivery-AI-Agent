import React, { useEffect, useRef, useState } from "react";
import {
  Send,
  UserCheck,
  Bot,
  Bell,
  Clock,
  CheckCircle2,
  ShieldAlert,
  MessageSquare,
} from "lucide-react";
import { api } from "../api";
import type { Conversation, Shipment } from "../types";
import { Card, StatusBadge, formatClock, labelize } from "./ui";

interface Props {
  shipments: Shipment[];
  activeAwb: string | null;
  onSelectAwb: (awb: string) => void;
  onOpenTimeline: (awb: string) => void;
  onRefresh: () => void;
}

const SAMPLE_QUICK_REPLIES = [
  "Please come tomorrow morning",
  "Main ghar pe nahi tha, parso subah theek hai",
  "The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 560038",
  "Yes, correct",
  "Can I pay online instead?",
  "Give me 20% discount",
  "STOP",
];

export function ChatView({ shipments, activeAwb, onSelectAwb, onOpenTimeline, onRefresh }: Props) {
  const [conv, setConv] = useState<Conversation | null>(null);
  const [input, setInput] = useState("");
  const [humanInput, setHumanInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [conv?.messages.length, sending]);

  useEffect(() => {
    if (!activeAwb) {
      setConv(null);
      return;
    }
    let alive = true;
    setLoading(true);
    setError("");
    api
      .startConversation(activeAwb)
      .then((res) => {
        if (alive) {
          setConv(res.conversation);
          onRefresh();
        }
      })
      .catch((err) => {
        if (alive) setError(err instanceof Error ? err.message : "Could not start conversation");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [activeAwb]);

  async function handleCustomerSend(textToSend?: string) {
    const text = (textToSend ?? input).trim();
    if (!conv || !text || sending) return;
    setSending(true);
    setError("");
    if (!textToSend) setInput("");
    try {
      const updated = await api.sendCustomerMessage(conv.id, text);
      setConv(updated);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  }

  async function handleHumanSend(e: React.FormEvent) {
    e.preventDefault();
    const text = humanInput.trim();
    if (!conv || !text || sending) return;
    setSending(true);
    setError("");
    setHumanInput("");
    try {
      const updated = await api.humanReply(conv.id, text);
      setConv(updated);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send ops reply");
    } finally {
      setSending(false);
    }
  }

  async function handleTakeover() {
    if (!conv) return;
    try {
      const updated = conv.owner === "human" ? await api.returnToAi(conv.id) : await api.takeover(conv.id);
      setConv(updated);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed");
    }
  }

  async function handleReminder() {
    if (!conv) return;
    try {
      const res = await api.sendReminder(conv.id);
      setConv(res.conversation);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reminder failed");
    }
  }

  async function handleDecision(decision: "approve" | "reject") {
    if (!conv || sending) return;
    setSending(true);
    setError("");
    try {
      const updated = await api.humanDecision(conv.id, decision);
      setConv(updated);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed");
    } finally {
      setSending(false);
    }
  }

  const isClosed = conv && ["closed", "opted_out", "handed_to_ops"].includes(conv.state);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Shipment selector sidebar */}
      <Card className="lg:col-span-3 flex flex-col max-h-[calc(100vh-9.5rem)] overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-3">
          <h3 className="text-sm font-semibold text-slate-900">Select Shipment</h3>
          <p className="text-xs text-slate-500">Launch or resume pilot chat</p>
        </div>
        <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
          {shipments.length === 0 && (
            <div className="p-4 text-xs text-slate-500">No shipments loaded yet. Sync TMS sandbox or load demo data from Overview.</div>
          )}
          {shipments.slice(0, 50).map((s) => {
            const active = s.awb === activeAwb;
            return (
              <button
                key={s.awb}
                onClick={() => onSelectAwb(s.awb)}
                className={`w-full px-4 py-3 text-left transition ${
                  active ? "bg-indigo-50/80 border-l-2 border-indigo-600" : "hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900 truncate">{s.awb}</span>
                  <span className="text-[10px] uppercase text-slate-500">{s.language}</span>
                </div>
                <div className="mt-0.5 text-[11px] text-slate-600 truncate">{s.brand} · {labelize(s.reason_code)}</div>
                <div className="mt-1.5 flex items-center justify-between gap-1">
                  <StatusBadge value={s.outcome} />
                  {s.owner === "human" && <span className="text-[10px] font-medium text-amber-700">Human</span>}
                </div>
              </button>
            );
          })}
        </div>
      </Card>

      {/* Main chat pane */}
      <Card className="lg:col-span-6 flex flex-col h-[calc(100vh-9.5rem)] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-xs font-semibold text-white">
              {conv ? conv.shipment.brand.slice(0, 2).toUpperCase() : "DL"}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate text-sm font-semibold text-slate-900">
                  {conv ? `${conv.shipment.customer_name || "Customer"} · ${conv.awb}` : "Simulated Pilot Chat"}
                </span>
                {conv && <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-600">{conv.language}</span>}
              </div>
              <div className="text-[11px] text-slate-500">
                Simulated Pilot Chat Channel (not live WhatsApp delivery)
              </div>
            </div>
          </div>

          {conv && (
            <div className="flex items-center gap-2">
              <button
                onClick={handleReminder}
                disabled={Boolean(isClosed) || conv.owner === "human"}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                title="Send reminder (max 1 per policy)"
              >
                <Bell className="h-3.5 w-3.5" /> Reminder ({conv.reminder_count})
              </button>
              <button
                onClick={handleTakeover}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                  conv.owner === "human"
                    ? "bg-indigo-600 text-white hover:bg-indigo-700"
                    : "border border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100"
                }`}
              >
                {conv.owner === "human" ? (
                  <>
                    <Bot className="h-3.5 w-3.5" /> Return to AI
                  </>
                ) : (
                  <>
                    <UserCheck className="h-3.5 w-3.5" /> Take Over
                  </>
                )}
              </button>
            </div>
          )}
        </div>

        {/* Messages */}
        <div className="chat-wallpaper flex-1 overflow-y-auto px-4 py-4 space-y-3">
          {!activeAwb && (
            <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
              <MessageSquare className="mb-2 h-8 w-8 text-slate-300" />
              <p className="text-sm font-medium text-slate-700">Choose a shipment to start a recovery conversation</p>
              <p className="mt-1 text-xs">Test English, Hindi, Hinglish, Tamil, STOP opt-out, or pincode validation.</p>
            </div>
          )}
          {loading && <p className="text-center text-xs text-slate-500">Opening conversation...</p>}
          {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</div>}

          {conv &&
            conv.messages.map((m) => {
              const isCustomer = m.role === "customer";
              const isHuman = m.role === "human_agent";
              return (
                <div key={m.id} className={`flex ${isCustomer ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-sm shadow-xs ${
                      isCustomer
                        ? "rounded-br-sm bg-indigo-600 text-white"
                        : isHuman
                        ? "rounded-bl-sm border border-amber-200 bg-amber-50 text-slate-900"
                        : "rounded-bl-sm border border-slate-200 bg-white text-slate-800"
                    }`}
                  >
                    <div className={`mb-1 flex items-center gap-1.5 text-[10px] font-medium ${isCustomer ? "text-indigo-100" : "text-slate-500"}`}>
                      {isCustomer ? "Customer" : isHuman ? "Human Ops Agent" : "Dellivery AI Agent"}
                      <span>· {formatClock(m.created_at)}</span>
                    </div>
                    <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p>
                  </div>
                </div>
              );
            })}

          {sending && (
            <div className="flex justify-start">
              <div className="rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-500 shadow-xs">
                Agent is processing & verifying TMS rules...
              </div>
            </div>
          )}

          {isClosed && conv && (
            <div className="flex justify-center pt-2">
              <div className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-700 shadow-xs">
                {conv.outcome === "opt_out" ? (
                  <ShieldAlert className="h-3.5 w-3.5 text-rose-500" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                )}
                Conversation {labelize(conv.state)} · Outcome: {labelize(conv.outcome)}
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Composer */}
        {conv && (
          <div className="border-t border-slate-200 bg-white p-3 space-y-2">
            {conv.owner === "human" && (
              <form onSubmit={handleHumanSend} className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50/60 p-2">
                <input
                  value={humanInput}
                  onChange={(e) => setHumanInput(e.target.value)}
                  placeholder="Reply as human ops specialist (AI paused)..."
                  className="flex-1 bg-transparent px-2 text-xs text-slate-900 placeholder:text-amber-700/70 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={!humanInput.trim() || sending}
                  className="rounded-md bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-700 disabled:opacity-40"
                >
                  Send as Ops
                </button>
              </form>
            )}

            <div className="flex flex-wrap gap-1.5">
              {SAMPLE_QUICK_REPLIES.slice(0, 5).map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={sending}
                  onClick={() => handleCustomerSend(q)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-600 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-40"
                >
                  {q.length > 30 ? `${q.slice(0, 30)}…` : q}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleCustomerSend();
              }}
              className="flex items-center gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Simulate customer message (English, Hindi, Hinglish, Tamil, or STOP)..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
              <button
                type="submit"
                disabled={!input.trim() || sending}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
              >
                <Send className="h-4 w-4" /> Send
              </button>
            </form>
          </div>
        )}
      </Card>

      {/* Shipment summary panel */}
      <Card className="lg:col-span-3 p-4 space-y-4 h-fit">
        <h3 className="text-sm font-semibold text-slate-900">Shipment Context</h3>
        {!conv ? (
          <p className="text-xs text-slate-500">Select a shipment to inspect its delivery issue and live agent state.</p>
        ) : (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-500">AWB</span>
              <span className="font-mono font-medium text-slate-900">{conv.awb}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Brand</span>
              <span className="font-medium text-slate-900">{conv.shipment.brand}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Phone (masked)</span>
              <span className="font-mono text-slate-700">{conv.shipment.customer_phone_masked}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500">COD Amount</span>
              <span className="font-medium text-slate-900">₹{conv.shipment.cod_amount}</span>
            </div>
            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Workflow</span>
                <span className="font-medium text-slate-900">{labelize(conv.workflow)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">State</span>
                <StatusBadge value={conv.state} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Owner</span>
                <StatusBadge value={conv.owner} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Outcome</span>
                <StatusBadge value={conv.outcome} />
              </div>
            </div>
            {conv.pending_action && (
              <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-indigo-900 space-y-2">
                <div>
                  <div className="font-semibold">Awaiting Confirmation (HITL)</div>
                  <div>Proposed: {labelize(conv.pending_action)}</div>
                </div>
                <div className="flex gap-2">
                  <button
                    disabled={sending}
                    onClick={() => handleDecision("approve")}
                    className="flex-1 rounded-md bg-emerald-600 px-2.5 py-1.5 text-[11px] font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    Approve
                  </button>
                  <button
                    disabled={sending}
                    onClick={() => handleDecision("reject")}
                    className="flex-1 rounded-md border border-rose-300 bg-white px-2.5 py-1.5 text-[11px] font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                  >
                    Reject
                  </button>
                </div>
              </div>
            )}
            <div className="border-t border-slate-100 pt-3 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">AI Confidence</span>
                <span className="font-semibold text-slate-900">
                  {conv.last_confidence != null ? `${Math.round(conv.last_confidence * 100)}%` : "Unscored"}
                </span>
              </div>
              {conv.escalation_reason && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-900">
                  <div className="font-semibold">Escalation Reason</div>
                  <div>{conv.escalation_reason}</div>
                </div>
              )}
              {conv.last_intent && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Last Intent</span>
                  <span className="font-medium text-slate-800">{labelize(conv.last_intent)}</span>
                </div>
              )}
              {conv.last_provider && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">NLU Source</span>
                  <span className="text-slate-700">{conv.last_provider}</span>
                </div>
              )}
              {conv.rto_risk && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">RTO Risk</span>
                  <span className="font-semibold text-slate-900">{conv.rto_risk.level.toUpperCase()} ({conv.rto_risk.score})</span>
                </div>
              )}
              {conv.last_reason && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Extracted Reason</span>
                  <span className="text-slate-700">{labelize(conv.last_reason)}</span>
                </div>
              )}
              {conv.last_preference && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Preference</span>
                  <span className="text-slate-700">{labelize(conv.last_preference)}</span>
                </div>
              )}
            </div>
            <div className="border-t border-slate-100 pt-3">
              <div className="font-medium text-slate-900">Failure Issue</div>
              <p className="mt-0.5 text-slate-600">{labelize(conv.shipment.reason_code)}</p>
              {conv.shipment.courier_remark && <p className="text-slate-500">{conv.shipment.courier_remark}</p>}
            </div>
            <button
              onClick={() => onOpenTimeline(conv.awb)}
              className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-medium text-slate-700 hover:bg-slate-50"
            >
              <Clock className="h-3.5 w-3.5" /> View Complete Timeline
            </button>
          </div>
        )}
      </Card>
    </div>
  );
}
