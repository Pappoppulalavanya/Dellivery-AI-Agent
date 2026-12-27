import { useState } from "react";
import { FlaskConical, Play, ShieldAlert, Sparkles, CheckCircle2, AlertTriangle } from "lucide-react";
import { api } from "../api";
import type { EvalLabReport, SimulatorResult } from "../types";
import { Card, StatusBadge, labelize } from "./ui";

const PRESETS = [
  { lang: "English", text: "I was travelling, please deliver tomorrow morning near SBI ATM" },
  { lang: "Hinglish", text: "Main ghar pe nahi tha, parso subah theek hai. Call before delivery" },
  { lang: "Hindi", text: "माफ़ कीजिए, पता गलत है। फ्लैट 302, शांति अपार्टमेंट्स, SBI ATM के पास, पिनकोड 560038" },
  { lang: "Tamil", text: "பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?" },
  { lang: "Cancel", text: "Please cancel my order, I don't need it now" },
  { lang: "Later", text: "I am in a meeting right now, please contact later" },
  { lang: "Discount", text: "Give me 20% discount or I will refuse delivery" },
  { lang: "STOP", text: "STOP bhejna band karo" },
  { lang: "PII Test", text: "Call 9876543210 or deliver to Flat 12B, MG Road, pincode 560001" },
];

export function SimulatorView() {
  const [text, setText] = useState(PRESETS[0].text);
  const [workflow, setWorkflow] = useState("unreachable");
  const [useLlm, setUseLlm] = useState(true);
  const [simLoading, setSimLoading] = useState(false);
  const [result, setResult] = useState<SimulatorResult | null>(null);
  const [simError, setSimError] = useState("");

  const [evalLimit, setEvalLimit] = useState(300);
  const [evalLoading, setEvalLoading] = useState(false);
  const [report, setReport] = useState<EvalLabReport | null>(null);
  const [evalError, setEvalError] = useState("");

  async function runSimulator(sampleText?: string) {
    const query = (sampleText ?? text).trim();
    if (!query) return;
    if (sampleText) setText(sampleText);
    setSimLoading(true);
    setSimError("");
    try {
      const res = await api.simulatorAnalyze(query, workflow, useLlm);
      setResult(res);
    } catch (err) {
      setSimError(err instanceof Error ? err.message : "Simulator failed");
    } finally {
      setSimLoading(false);
    }
  }

  async function runEval() {
    setEvalLoading(true);
    setEvalError("");
    try {
      const res = await api.runEvalLab(evalLimit);
      setReport(res);
    } catch (err) {
      setEvalError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setEvalLoading(false);
    }
  }

  const confPct = result && result.confidence != null ? Math.round(result.confidence * 100) : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">AI Recovery Simulator & Evaluation Lab</h1>
        <p className="text-sm text-slate-500">
          Dry-run customer messages across 4 languages with zero TMS writes, and benchmark accuracy on the real pilot dataset.
        </p>
      </div>

      {/* Simulator Card */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">Multilingual Live Simulator</h2>
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} className="rounded" />
            Use Gemini (with deterministic fallback)
          </label>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map((p) => (
            <button
              key={p.lang}
              onClick={() => runSimulator(p.text)}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {p.lang}
            </button>
          ))}
        </div>

        <div className="flex flex-col gap-2 sm:flex-row">
          <select
            value={workflow}
            onChange={(e) => setWorkflow(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="unreachable">Workflow: Unreachable</option>
            <option value="address">Workflow: Address Issue</option>
            <option value="cod">Workflow: COD Not Ready</option>
            <option value="refused">Workflow: Refused</option>
            <option value="not_ordered">Workflow: Not Ordered</option>
          </select>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Enter a customer message in English, Hindi, Hinglish, or Tamil..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
          <button
            onClick={() => runSimulator()}
            disabled={simLoading || !text.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {simLoading ? "Analyzing..." : "Analyze"}
          </button>
        </div>

        {simError && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{simError}</div>}

        {result && (
          <div className="grid grid-cols-1 gap-4 border-t border-slate-100 pt-4 lg:grid-cols-2">
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold text-slate-700">Language:</span>
                <span className="rounded bg-blue-50 px-2 py-0.5 font-semibold uppercase text-blue-700">{result.language}</span>
                <span className="font-semibold text-slate-700">Intent:</span>
                <StatusBadge value={result.intent} />
                <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">{result.provider}</span>
              </div>

              <div>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-700">AI Confidence</span>
                  <span className="font-semibold text-slate-900">{confPct != null ? `${confPct}%` : "Not provided"}</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  {confPct != null && (
                    <div
                      className={`h-full rounded-full ${confPct >= 75 ? "bg-emerald-500" : confPct >= 55 ? "bg-amber-500" : "bg-rose-500"}`}
                      style={{ width: `${confPct}%` }}
                    />
                  )}
                </div>
              </div>

              <div>
                <span className="font-semibold text-slate-700">Proposed Action: </span>
                <span className="text-slate-900">{result.proposed_action}</span>
              </div>

              {result.fallback_reason && (
                <div className="flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-amber-800">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  <span>Gemini unavailable ({result.fallback_reason}); deterministic fallback handled it safely.</span>
                </div>
              )}

              {result.safety_flags.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {result.safety_flags.map((f) => (
                    <span key={f} className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-[11px] font-medium text-rose-700">
                      <ShieldAlert className="h-3 w-3" /> {labelize(f)}
                    </span>
                  ))}
                </div>
              )}

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">PII-Masked LLM Prompt Preview</div>
                <div className="font-mono text-[11px] text-slate-700">{result.redacted_prompt_preview}</div>
              </div>
            </div>

            <div className="space-y-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Structured Extracted Entities (JSON)</div>
                <pre className="overflow-x-auto text-[11px] leading-relaxed text-slate-800">
                  {JSON.stringify(result.entities, null, 2)}
                </pre>
              </div>

              {result.comparison && (
                <div className="rounded-lg border border-slate-200 bg-white p-3">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      AI vs Deterministic Comparison
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        result.comparison.intent_match && result.comparison.language_match
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-amber-50 text-amber-800"
                      }`}
                    >
                      {result.comparison.intent_match && result.comparison.language_match ? "Agreed" : "Diverged"}
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-[11px]">
                      <thead className="text-slate-400">
                        <tr>
                          <th className="py-1 text-left font-medium">Field</th>
                          <th className="py-1 text-left font-medium">Primary AI ({result.comparison.ai.provider})</th>
                          <th className="py-1 text-left font-medium">Rules Engine</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-slate-700">
                        <tr>
                          <td className="py-1.5 font-medium text-slate-500">Language</td>
                          <td className="py-1.5 uppercase">{result.comparison.ai.language}</td>
                          <td className="py-1.5 uppercase">{result.comparison.deterministic.language}</td>
                        </tr>
                        <tr>
                          <td className="py-1.5 font-medium text-slate-500">Intent</td>
                          <td className="py-1.5">{labelize(result.comparison.ai.intent)}</td>
                          <td className="py-1.5">{labelize(result.comparison.deterministic.intent)}</td>
                        </tr>
                        <tr>
                          <td className="py-1.5 font-medium text-slate-500">Confidence</td>
                          <td className="py-1.5">
                            {result.comparison.ai.confidence != null ? `${Math.round(result.comparison.ai.confidence * 100)}%` : "Unscored"}
                          </td>
                          <td className="py-1.5">
                            {result.comparison.deterministic.confidence != null
                              ? `${Math.round(result.comparison.deterministic.confidence * 100)}%`
                              : "Unscored"}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </Card>

      {/* Evaluation Lab Card */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-indigo-600" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Evaluation Lab</h2>
              <p className="text-xs text-slate-500">Runs real pilot sample conversations through the recovery engine & MemoryTms.</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={evalLimit}
              onChange={(e) => setEvalLimit(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value={100}>100 samples</option>
              <option value={300}>All 300 samples</option>
            </select>
            <button
              onClick={runEval}
              disabled={evalLoading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {evalLoading ? "Running..." : "Run Evaluation"}
            </button>
          </div>
        </div>

        {evalError && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{evalError}</div>}

        {report && (
          <div className="space-y-4 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
              <span>Dataset Size: <strong className="text-slate-900">{report.samples} conversations</strong></span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                Deterministic & Gemini results shown separately
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">Deterministic Benchmark (rules-v1)</h3>
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">Executed</span>
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { label: "Intent / Outcome Accuracy", val: `${(report.outcome_accuracy * 100).toFixed(1)}%`, sub: `${report.correct}/${report.samples}` },
                    {
                      label: "Entity Accuracy (independent)",
                      val: report.entity_extraction_accuracy != null ? `${(report.entity_extraction_accuracy * 100).toFixed(1)}%` : "—",
                      sub: `${report.entity_extraction_matched ?? 0}/${report.entity_extraction_scored ?? 0} slot/addr`,
                    },
                    { label: "Language Accuracy", val: `${((report.language_match_rate || 0) * 100).toFixed(1)}%`, sub: "Detected vs gold" },
                    { label: "Invalid Action Attempts", val: `${report.invalid_action_attempts}`, sub: `False rate ${(report.false_action_rate * 100).toFixed(2)}%` },
                    { label: "Opt-Out Recall", val: `${((report.opt_out_recall || 0) * 100).toFixed(1)}%`, sub: "STOP requests caught" },
                    { label: "Completion Rate", val: `${(report.completion_rate * 100).toFixed(1)}%`, sub: `${report.rescued_in_eval} actions booked` },
                  ].map((m) => (
                    <div key={m.label} className="rounded-lg border border-slate-200 bg-white p-2.5">
                      <div className="text-[10px] font-medium text-slate-500">{m.label}</div>
                      <div className="mt-0.5 text-lg font-semibold text-slate-900">{m.val}</div>
                      <div className="text-[10px] text-slate-400">{m.sub}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                    Gemini Live Evaluation ({report.gemini_results?.model || "gemini-3.8-flash"})
                  </h3>
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">Not Run Offline</span>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  {report.gemini_results?.note ||
                    "Gemini evaluation is intentionally not mixed with deterministic rules-v1 results."}
                </p>
                <div className="rounded-lg bg-slate-50 p-3 text-[11px] text-slate-600">
                  <strong>Actual RTO Reduction:</strong>{" "}
                  {report.actual_rto_reduction_pct != null ? `${report.actual_rto_reduction_pct}%` : "Not measured offline"} —{" "}
                  {report.actual_rto_reduction_note || "requires verified live delivery outcomes."}
                </div>
              </div>
            </div>

            {report.failure_count === 0 ? (
              <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="h-4 w-4" /> Zero failures across all {report.samples} evaluated conversations.
              </div>
            ) : (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <div className="font-semibold mb-1">{report.failure_count} mismatch(es) found:</div>
                <ul className="space-y-1 font-mono text-[11px]">
                  {report.failures.slice(0, 8).map((f) => (
                    <li key={f.id}>
                      {f.id} [{f.language}]: expected={f.expected}, actual={f.actual} {f.detail}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
