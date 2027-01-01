"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Clock,
  Inbox,
  Loader2,
  Mail,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  CommunicationAuditResponse,
  CommunicationListResponse,
  CommunicationLog,
  fetchAllCommunications,
  fetchCommunicationAudit,
  sendApprovedCommunication,
} from "@/lib/api";

const STATUS_BADGE: Record<string, string> = {
  draft: "bg-slate-100 text-slate-700",
  pending_approval: "bg-amber-100 text-amber-800",
  approved: "bg-sky-100 text-sky-700",
  sending: "bg-indigo-100 text-indigo-700",
  sent: "bg-emerald-100 text-emerald-700",
  failed: "bg-rose-100 text-rose-700",
  rejected: "bg-slate-200 text-slate-600",
};

export default function CommunicationsHistoryPage() {
  const [data, setData] = useState<CommunicationListResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [audit, setAudit] = useState<CommunicationAuditResponse | null>(null);
  const [auditLoading, setAuditLoading] = useState(false);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAllCommunications({ status: statusFilter, search });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load communication history.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleInspectAudit(commId: string) {
    if (selectedId === commId) {
      setSelectedId(null);
      setAudit(null);
      return;
    }
    setSelectedId(commId);
    setAuditLoading(true);
    try {
      const res = await fetchCommunicationAudit(commId);
      setAudit(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audit trail.");
    } finally {
      setAuditLoading(false);
    }
  }

  async function handleDirectSendOrRetry(commId: string) {
    setRetryingId(commId);
    setError(null);
    try {
      await sendApprovedCommunication(commId);
      await loadData();
      if (selectedId === commId) {
        const refreshed = await fetchCommunicationAudit(commId);
        setAudit(refreshed);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send email.");
    } finally {
      setRetryingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold tracking-tight text-slate-900">
            <Mail className="h-6 w-6 text-indigo-600" />
            Communication History & Audit Trail
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Full record of AI drafts, human approvals, delivery outcomes, and retry actions.
          </p>
        </div>

        <button
          type="button"
          onClick={loadData}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* KPI Cards */}
      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Total</span>
            <Mail className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">{data?.summary?.total ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Sent</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-emerald-600">{data?.summary?.sent ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Pending Approval</span>
            <Clock className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-amber-600">
            {data?.summary?.pending_approval ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Failed</span>
            <XCircle className="h-4 w-4 text-rose-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-rose-600">{data?.summary?.failed ?? 0}</p>
        </div>
      </div>

      {/* Filters */}
      <div className="mt-6 flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by recipient email, subject, or content..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          aria-label="Filter by communication status"
        >
          <option value="all">All Statuses</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="approved">Approved</option>
          <option value="sending">Sending</option>
          <option value="sent">Sent</option>
          <option value="failed">Failed</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {error && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* List + Audit Panel */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
          {loading ? (
            <div className="flex items-center justify-center gap-3 py-16 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
              Loading communication history...
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="flex flex-col items-center justify-center px-4 py-16 text-center">
              <Inbox className="h-10 w-10 text-slate-300" />
              <h3 className="mt-3 text-base font-semibold text-slate-900">
                No communications yet
              </h3>
              <p className="mt-1 text-sm text-slate-500">
                Draft an email from any lead in the CRM to begin tracking communications.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-200">
              {data.items.map((comm: CommunicationLog) => (
                <div
                  key={comm.id}
                  className={`p-5 transition hover:bg-slate-50/70 ${
                    selectedId === comm.id ? "bg-indigo-50/40" : ""
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                            STATUS_BADGE[comm.status] || STATUS_BADGE.draft
                          }`}
                        >
                          {comm.status.replace(/_/g, " ")}
                        </span>
                        {comm.ai_generated && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                            <Bot className="h-3 w-3" />
                            {comm.ai_model || "Gemini"}
                          </span>
                        )}
                      </div>
                      <h3 className="text-sm font-semibold text-slate-900">{comm.subject}</h3>
                      <p className="text-xs text-slate-500">
                        To: <strong>{comm.recipient_email}</strong> ·{" "}
                        {new Date(comm.created_at).toLocaleString()}
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      {(comm.status === "approved" || comm.status === "failed") && (
                        <button
                          type="button"
                          disabled={retryingId === comm.id}
                          onClick={() => handleDirectSendOrRetry(comm.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {retryingId === comm.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Send className="h-3.5 w-3.5" />
                          )}
                          {comm.status === "failed" ? "Retry Send" : "Send Now"}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleInspectAudit(comm.id)}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        {selectedId === comm.id ? "Hide Audit" : "Audit Trail"}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Audit Trail Side Panel */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <ShieldCheck className="h-5 w-5 text-indigo-600" />
            Audit Trail
          </h2>

          {!selectedId ? (
            <p className="mt-4 text-sm text-slate-500">
              Select any communication and click <strong>Audit Trail</strong> to inspect its
              approval decisions, message ID, and timeline events.
            </p>
          ) : auditLoading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Loading audit trail...
            </div>
          ) : audit ? (
            <div className="mt-4 space-y-5 text-sm">
              <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700 space-y-1">
                <div>
                  <span className="text-slate-500">Lead:</span>{" "}
                  <Link
                    href={`/dashboard/leads/${audit.communication.lead_id}`}
                    className="font-semibold text-indigo-600 hover:underline"
                  >
                    Inspect Lead →
                  </Link>
                </div>
                {audit.communication.provider_message_id && (
                  <div className="break-all">
                    <span className="text-slate-500">Message ID:</span>{" "}
                    <span className="font-mono">{audit.communication.provider_message_id}</span>
                  </div>
                )}
                {audit.communication.sent_at && (
                  <div>
                    <span className="text-slate-500">Sent At:</span>{" "}
                    {new Date(audit.communication.sent_at).toLocaleString()}
                  </div>
                )}
                {audit.communication.error_message && (
                  <div className="text-rose-700">
                    <span className="font-semibold">Error:</span>{" "}
                    {audit.communication.error_message}
                  </div>
                )}
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Approval Decisions
                </h3>
                {audit.approvals.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No approval records.</p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {audit.approvals.map((app) => (
                      <div key={app.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold uppercase text-slate-800">
                            {app.status}
                          </span>
                          <span className="text-slate-500">
                            {app.reviewed_by || app.requested_by}
                          </span>
                        </div>
                        {app.decision_note && (
                          <p className="mt-1 text-slate-600">&ldquo;{app.decision_note}&rdquo;</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Activity Events
                </h3>
                <div className="mt-2 space-y-3">
                  {audit.events.map((ev) => (
                    <div key={ev.id} className="border-l-2 border-indigo-200 pl-3 text-xs">
                      <span className="font-semibold uppercase text-indigo-600">
                        {ev.event_type.replace(/_/g, " ")}
                      </span>
                      <p className="mt-0.5 text-slate-700">{ev.description}</p>
                      <span className="text-slate-400">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
