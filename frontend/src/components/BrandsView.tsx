import { useState } from "react";
import { Shield, Save } from "lucide-react";
import { api } from "../api";
import type { BrandConfig } from "../types";
import { Card } from "./ui";

const LANG_OPTIONS = ["en", "hi", "hinglish", "ta"];
const ACTION_OPTIONS = ["reattempt", "address_update", "prepaid", "rto"];

export function BrandsView({ brands, onSaved }: { brands: BrandConfig[]; onSaved: () => void }) {
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<Partial<BrandConfig>>({});
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState("");

  function startEdit(b: BrandConfig) {
    setEditing(b.name);
    setDraft({
      tone: b.tone,
      languages: [...b.languages],
      allowed_actions: [...b.allowed_actions],
      reminder_limit: b.reminder_limit,
      reminder_after_minutes: b.reminder_after_minutes,
    });
    setNote("");
  }

  function toggleItem(field: "languages" | "allowed_actions", item: string) {
    const current = new Set(draft[field] || []);
    if (current.has(item)) current.delete(item);
    else current.add(item);
    setDraft({ ...draft, [field]: Array.from(current) });
  }

  async function save(name: string) {
    setSaving(true);
    try {
      await api.updateBrand(name, draft);
      setNote(`Saved configuration for ${name}.`);
      setEditing(null);
      onSaved();
    } catch (err) {
      setNote(err instanceof Error ? err.message : "Failed to save brand");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Brand Configuration</h1>
        <p className="text-sm text-slate-500">Customize tone, languages, allowed recovery actions, and reminder limits per brand.</p>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs text-indigo-900">
        <Shield className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
        <p>
          <strong>Global safety guardrails always apply:</strong> Brand settings can never override STOP opt-out,
          abuse de-escalation, the ban on discount/refund promises, or PII redaction.
        </p>
      </div>

      {note && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-800">{note}</div>}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {brands.map((b) => {
          const isEdit = editing === b.name;
          return (
            <Card key={b.name} className="p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">{b.name}</h3>
                {!isEdit ? (
                  <button
                    onClick={() => startEdit(b)}
                    className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Configure
                  </button>
                ) : (
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => setEditing(null)}
                      className="rounded-md border border-slate-200 px-2.5 py-1 text-xs text-slate-600"
                    >
                      Cancel
                    </button>
                    <button
                      disabled={saving}
                      onClick={() => save(b.name)}
                      className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-700"
                    >
                      <Save className="h-3 w-3" /> Save
                    </button>
                  </div>
                )}
              </div>

              {!isEdit ? (
                <div className="space-y-2 text-xs text-slate-600">
                  <p><strong className="text-slate-800">Tone:</strong> {b.tone}</p>
                  <p><strong className="text-slate-800">Languages:</strong> {b.languages.join(", ").toUpperCase()}</p>
                  <p><strong className="text-slate-800">Allowed Actions:</strong> {b.allowed_actions.join(", ")}</p>
                  <p><strong className="text-slate-800">Reminders:</strong> Max {b.reminder_limit} after {b.reminder_after_minutes} mins</p>
                </div>
              ) : (
                <div className="space-y-3 text-xs">
                  <div>
                    <label className="mb-1 block font-medium text-slate-700">Tone</label>
                    <input
                      value={draft.tone || ""}
                      onChange={(e) => setDraft({ ...draft, tone: e.target.value })}
                      className="w-full rounded-md border border-slate-300 px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-medium text-slate-700">Supported Languages</label>
                    <div className="flex flex-wrap gap-1.5">
                      {LANG_OPTIONS.map((l) => (
                        <button
                          key={l}
                          type="button"
                          onClick={() => toggleItem("languages", l)}
                          className={`rounded-full px-2.5 py-1 text-[11px] font-medium uppercase border ${
                            draft.languages?.includes(l)
                              ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                              : "border-slate-200 bg-white text-slate-500"
                          }`}
                        >
                          {l}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <label className="mb-1 block font-medium text-slate-700">Allowed Recovery Actions</label>
                    <div className="flex flex-wrap gap-1.5">
                      {ACTION_OPTIONS.map((a) => (
                        <button
                          key={a}
                          type="button"
                          onClick={() => toggleItem("allowed_actions", a)}
                          className={`rounded-full px-2.5 py-1 text-[11px] font-medium border ${
                            draft.allowed_actions?.includes(a)
                              ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                              : "border-slate-200 bg-white text-slate-500"
                          }`}
                        >
                          {a}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1 block font-medium text-slate-700">Max Reminders</label>
                      <input
                        type="number"
                        min={0}
                        max={2}
                        value={draft.reminder_limit ?? 1}
                        onChange={(e) => setDraft({ ...draft, reminder_limit: Number(e.target.value) })}
                        className="w-full rounded-md border border-slate-300 px-2.5 py-1.5"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block font-medium text-slate-700">Delay (mins)</label>
                      <input
                        type="number"
                        min={5}
                        max={1440}
                        value={draft.reminder_after_minutes ?? 30}
                        onChange={(e) => setDraft({ ...draft, reminder_after_minutes: Number(e.target.value) })}
                        className="w-full rounded-md border border-slate-300 px-2.5 py-1.5"
                      />
                    </div>
                  </div>
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
