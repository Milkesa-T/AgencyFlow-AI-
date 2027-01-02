"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Bot,
  CalendarClock,
  CheckCircle2,
  Clock,
  Loader2,
  MailCheck,
  Send,
  Shield,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  CommunicationLog,
  EmailTemplate,
  FollowUpTask,
  LeadDetail,
  cancelFollowUp,
  draftEmailForLead,
  fetchLeadCommunications,
  fetchLeadDetail,
  fetchLeadFollowUps,
  fetchTemplates,
  renderTemplateForLead,
  rescheduleFollowUp,
  scheduleLeadFollowUp,
} from "@/lib/api";

export default function LeadDetailPage() {
  const params = useParams<{ id: string }>();
  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [comms, setComms] = useState<CommunicationLog[]>([]);
  const [followUps, setFollowUps] = useState<FollowUpTask[]>([]);
  const [followUpDate, setFollowUpDate] = useState<string>("");
  const [followUpNote, setFollowUpNote] = useState<string>("");
  const [followUpBusy, setFollowUpBusy] = useState(false);
  const [followUpMsg, setFollowUpMsg] = useState<string | null>(null);
  const [templates, setTemplates] = useState<EmailTemplate[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>("");
  const [tone, setTone] = useState<"professional" | "friendly" | "concise">("professional");
  const [drafting, setDrafting] = useState(false);
  const [draftError, setDraftError] = useState<string | null>(null);
  const [draftSuccess, setDraftSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.id) return;
    setLoading(true);
    Promise.all([
      fetchLeadDetail(params.id),
      fetchLeadCommunications(params.id).catch(() => ({ items: [], total: 0 })),
      fetchTemplates(true).catch(() => ({ items: [], total: 0 })),
      fetchLeadFollowUps(params.id).catch(() => ({ items: [], total: 0 })),
    ])
      .then(([leadRes, commsRes, tplRes, fuRes]) => {
        setLead(leadRes);
        setComms(commsRes.items);
        setTemplates(tplRes.items);
        setFollowUps(fuRes.items);
        if (tplRes.items.length > 0) {
          setSelectedTemplateId(tplRes.items[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load lead."))
      .finally(() => setLoading(false));
  }, [params?.id]);

  async function refreshFollowUps() {
    if (!params?.id) return;
    const res = await fetchLeadFollowUps(params.id);
    setFollowUps(res.items);
  }

  async function handleScheduleFollowUp(e: React.FormEvent) {
    e.preventDefault();
    if (!lead || !followUpDate) return;
    setFollowUpBusy(true);
    setFollowUpMsg(null);
    try {
      await scheduleLeadFollowUp(lead.id, {
        scheduled_for: new Date(followUpDate).toISOString(),
        sequence_number: followUps.length + 1,
        note: followUpNote.trim() || undefined,
      });
      setFollowUpDate("");
      setFollowUpNote("");
      await refreshFollowUps();
      setFollowUpMsg("Follow-up scheduled.");
    } catch (err) {
      setFollowUpMsg(err instanceof Error ? err.message : "Failed to schedule follow-up.");
    } finally {
      setFollowUpBusy(false);
    }
  }

  async function handleDelayOneDay(task: FollowUpTask) {
    setFollowUpBusy(true);
    setFollowUpMsg(null);
    try {
      const nextDate = new Date(
        Math.max(Date.now(), new Date(task.scheduled_for).getTime()) + 24 * 60 * 60 * 1000
      );
      await rescheduleFollowUp(task.id, { scheduled_for: nextDate.toISOString() });
      await refreshFollowUps();
      setFollowUpMsg(`Follow-up #${task.sequence_number} rescheduled +24h.`);
    } catch (err) {
      setFollowUpMsg(err instanceof Error ? err.message : "Failed to reschedule.");
    } finally {
      setFollowUpBusy(false);
    }
  }

  async function handleCancelFollowUp(task: FollowUpTask) {
    setFollowUpBusy(true);
    setFollowUpMsg(null);
    try {
      await cancelFollowUp(task.id, "Cancelled from Lead CRM");
      await refreshFollowUps();
      setFollowUpMsg(`Follow-up #${task.sequence_number} cancelled.`);
    } catch (err) {
      setFollowUpMsg(err instanceof Error ? err.message : "Failed to cancel.");
    } finally {
      setFollowUpBusy(false);
    }
  }

  async function refreshCommunications() {
    if (!params?.id) return;
    const res = await fetchLeadCommunications(params.id);
    setComms(res.items);
  }

  async function handleDraftWithGemini() {
    if (!lead) return;
    setDrafting(true);
    setDraftError(null);
    setDraftSuccess(null);
    try {
      await draftEmailForLead(lead.id, { tone });
      await refreshCommunications();
      setDraftSuccess("Gemini draft created and sent to the Approval Queue.");
    } catch (err) {
      setDraftError(err instanceof Error ? err.message : "Failed to generate Gemini draft.");
    } finally {
      setDrafting(false);
    }
  }

  async function handleRenderTemplate() {
    if (!lead || !selectedTemplateId) return;
    setDrafting(true);
    setDraftError(null);
    setDraftSuccess(null);
    try {
      await renderTemplateForLead(selectedTemplateId, lead.id);
      await refreshCommunications();
      setDraftSuccess("Template draft created and sent to the Approval Queue.");
    } catch (err) {
      setDraftError(err instanceof Error ? err.message : "Failed to render template.");
    } finally {
      setDrafting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 py-24 text-sm text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
        Loading lead details...
      </div>
    );
  }

  if (error || !lead) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <div className="flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
          <span>{error || "Lead not found."}</span>
        </div>
        <Link
          href="/dashboard/leads"
          className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-indigo-600 hover:text-indigo-800"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Lead CRM
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <Link
        href="/dashboard/leads"
        className="inline-flex items-center gap-2 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Lead CRM
      </Link>

      <div className="mt-4 flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{lead.name}</h1>
            <span className="rounded-full bg-indigo-50 px-3 py-0.5 text-xs font-semibold uppercase text-indigo-700">
              {lead.category}
            </span>
            <span className="rounded-full bg-slate-100 px-3 py-0.5 text-xs font-medium text-slate-700">
              {lead.status}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            {lead.email}
            {lead.company ? ` · ${lead.company}` : ""}
            {lead.phone ? ` · ${lead.phone}` : ""}
          </p>
        </div>

        <div className="flex items-center gap-6">
          <div className="text-right">
            <span className="block text-xs font-medium uppercase text-slate-500">
              Deterministic Score
            </span>
            <span className="text-3xl font-bold text-indigo-600">{lead.score}/100</span>
          </div>
          <div className="text-right">
            <span className="block text-xs font-medium uppercase text-slate-500">Assigned To</span>
            <span className="text-sm font-semibold text-slate-900">
              {lead.assigned_to || "Unassigned"}
            </span>
          </div>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left 2 Columns */}
        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">Submitted Enquiry</h2>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
              {lead.project_description}
            </p>
            <div className="mt-4 flex flex-wrap gap-3 text-xs text-slate-600">
              <span className="rounded-lg bg-slate-100 px-3 py-1">
                Service: {lead.service_interest.replace(/_/g, " ")}
              </span>
              <span className="rounded-lg bg-slate-100 px-3 py-1">
                Budget: {lead.budget_range.replace(/_/g, " ")}
              </span>
              <span className="rounded-lg bg-slate-100 px-3 py-1">Urgency: {lead.urgency}</span>
              <span className="rounded-lg bg-slate-100 px-3 py-1">Source: {lead.source}</span>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <Bot className="h-5 w-5 text-indigo-600" />
                Gemini Structured Extraction
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                {lead.analysis_status.replace(/_/g, " ")}
              </span>
            </div>

            {lead.analysis ? (
              <div className="mt-4 space-y-4">
                <p className="text-sm leading-relaxed text-slate-700">{lead.analysis.summary}</p>
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-slate-50 p-4 text-sm sm:grid-cols-4">
                  <div>
                    <span className="block text-xs text-slate-500">Budget Tier</span>
                    <span className="font-semibold text-slate-900">{lead.analysis.budget_tier}</span>
                  </div>
                  <div>
                    <span className="block text-xs text-slate-500">Est. Budget</span>
                    <span className="font-semibold text-slate-900">
                      {lead.analysis.estimated_budget
                        ? `$${lead.analysis.estimated_budget.toLocaleString()}`
                        : "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-xs text-slate-500">Urgency</span>
                    <span className="font-semibold text-slate-900">
                      {lead.analysis.urgency_level}
                    </span>
                  </div>
                  <div>
                    <span className="block text-xs text-slate-500">AI Confidence</span>
                    <span className="font-semibold text-indigo-600">
                      {Math.round(lead.analysis.ai_confidence * 100)}%
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Key Requirements
                    </h3>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-700">
                      {lead.analysis.key_requirements.map((req, idx) => (
                        <li key={idx}>{req}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Missing Info to Clarify
                    </h3>
                    {lead.analysis.missing_info.length > 0 ? (
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-amber-700">
                        {lead.analysis.missing_info.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-2 text-sm text-slate-500">None flagged.</p>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <p className="mt-3 text-sm text-slate-500">
                Awaiting n8n + Gemini extraction callback. Status:{" "}
                <strong className="text-slate-700">{lead.analysis_status}</strong>.
              </p>
            )}
          </div>

          {/* Outreach & Drafts */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <Send className="h-4 w-4 text-indigo-600" />
                Outreach & Email Drafts
              </h2>
              <Link
                href="/dashboard/approvals"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                <ShieldCheck className="h-4 w-4" />
                Open Approval Queue →
              </Link>
            </div>

            <div className="mt-4 flex flex-col gap-3 rounded-xl bg-slate-50 p-4 sm:flex-row sm:items-center">
              <div className="flex flex-1 items-center gap-2">
                <select
                  value={tone}
                  onChange={(e) =>
                    setTone(e.target.value as "professional" | "friendly" | "concise")
                  }
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
                  aria-label="Draft tone"
                >
                  <option value="professional">Professional</option>
                  <option value="friendly">Friendly</option>
                  <option value="concise">Concise</option>
                </select>
                <button
                  type="button"
                  disabled={drafting}
                  onClick={handleDraftWithGemini}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {drafting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Bot className="h-3.5 w-3.5" />
                  )}
                  Draft with Gemini
                </button>
              </div>

              {templates.length > 0 && (
                <div className="flex items-center gap-2">
                  <select
                    value={selectedTemplateId}
                    onChange={(e) => setSelectedTemplateId(e.target.value)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
                    aria-label="Email template"
                  >
                    {templates.map((tpl) => (
                      <option key={tpl.id} value={tpl.id}>
                        {tpl.name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={drafting}
                    onClick={handleRenderTemplate}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                  >
                    Use Template
                  </button>
                </div>
              )}
            </div>

            {draftError && (
              <p className="mt-3 text-xs font-medium text-rose-600">{draftError}</p>
            )}
            {draftSuccess && (
              <p className="mt-3 text-xs font-medium text-emerald-700">{draftSuccess}</p>
            )}

            <div className="mt-4 space-y-3">
              {comms.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No email drafts or sent communications yet.
                </p>
              ) : (
                comms.map((comm) => (
                  <div
                    key={comm.id}
                    className="rounded-xl border border-slate-200 p-4 text-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">{comm.subject}</span>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {comm.status.replace(/_/g, " ")}
                      </span>
                    </div>
                    <p className="mt-1.5 line-clamp-3 whitespace-pre-wrap text-xs text-slate-600">
                      {comm.body_text}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Follow-Up Schedule */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <CalendarClock className="h-4 w-4 text-indigo-600" />
              Follow-Up Schedule
            </h2>

            <form
              onSubmit={handleScheduleFollowUp}
              className="mt-4 flex flex-col gap-3 rounded-xl bg-slate-50 p-4 sm:flex-row sm:items-center"
            >
              <input
                type="datetime-local"
                required
                value={followUpDate}
                onChange={(e) => setFollowUpDate(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                aria-label="Follow-up date and time"
              />
              <input
                type="text"
                value={followUpNote}
                onChange={(e) => setFollowUpNote(e.target.value)}
                placeholder="Optional note (e.g., Check on proposal)"
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              />
              <button
                type="submit"
                disabled={followUpBusy}
                className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Schedule
              </button>
            </form>

            {followUpMsg && (
              <p className="mt-2 text-xs font-medium text-slate-700">{followUpMsg}</p>
            )}

            <div className="mt-4 space-y-2.5">
              {followUps.length === 0 ? (
                <p className="text-sm text-slate-500">No follow-ups scheduled for this lead.</p>
              ) : (
                followUps.map((task) => (
                  <div
                    key={task.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5 text-xs"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900">
                          Follow-up #{task.sequence_number}
                        </span>
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium uppercase text-slate-700">
                          {task.status}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-600">
                        Scheduled: {new Date(task.scheduled_for).toLocaleString()}
                        {task.note ? ` · ${task.note}` : ""}
                      </p>
                      {task.cancelled_reason && (
                        <p className="mt-0.5 text-rose-600">Reason: {task.cancelled_reason}</p>
                      )}
                    </div>

                    {(task.status === "scheduled" || task.status === "failed") && (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={followUpBusy}
                          onClick={() => handleDelayOneDay(task)}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                        >
                          +24h
                        </button>
                        <button
                          type="button"
                          disabled={followUpBusy}
                          onClick={() => handleCancelFollowUp(task)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1 font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Shield className="h-4 w-4 text-indigo-600" />
              Score Breakdown
            </h2>
            <div className="mt-4 space-y-2.5 text-sm">
              {lead.score_breakdown ? (
                Object.entries(lead.score_breakdown).map(([key, val]) => (
                  <div key={key} className="flex items-center justify-between">
                    <span className="capitalize text-slate-600">{key.replace(/_/g, " ")}</span>
                    <span className="font-semibold text-slate-900">+{val} pts</span>
                  </div>
                ))
              ) : (
                <p className="text-slate-500">No breakdown recorded.</p>
              )}
            </div>

            <div className="mt-5 space-y-2 border-t border-slate-200 pt-4 text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <MailCheck
                  className={`h-4 w-4 ${
                    lead.acknowledgement_sent ? "text-emerald-600" : "text-slate-300"
                  }`}
                />
                <span>
                  Customer Acknowledgement:{" "}
                  <strong>{lead.acknowledgement_sent ? "Sent" : "Pending"}</strong>
                </span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2
                  className={`h-4 w-4 ${
                    lead.agent_notified ? "text-emerald-600" : "text-slate-300"
                  }`}
                />
                <span>
                  Agent Notification: <strong>{lead.agent_notified ? "Sent" : "Pending"}</strong>
                </span>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Clock className="h-4 w-4 text-indigo-600" />
              Activity Timeline
            </h2>
            <div className="mt-4 space-y-4">
              {lead.activities.map((act) => (
                <div key={act.id} className="border-l-2 border-indigo-200 pl-3 text-sm">
                  <div className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
                    {act.event_type.replace(/_/g, " ")}
                  </div>
                  <p className="mt-0.5 text-slate-700">{act.description}</p>
                  <span className="mt-1 block text-xs text-slate-400">
                    {new Date(act.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
