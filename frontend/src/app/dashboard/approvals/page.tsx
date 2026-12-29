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
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  Approval,
  approveRequest,
  fetchApprovals,
  rejectRequest,
} from "@/lib/api";

const STATUS_BADGE: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800 border-amber-200",
  approved: "bg-emerald-100 text-emerald-700 border-emerald-200",
  rejected: "bg-rose-100 text-rose-700 border-rose-200",
  expired: "bg-slate-100 text-slate-600 border-slate-200",
  cancelled: "bg-slate-100 text-slate-600 border-slate-200",
};

interface DraftEditState {
  subject: string;
  bodyText: string;
  note: string;
}

export default function ApprovalsPage() {
  const [items, setItems] = useState<Approval[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("pending");
  const [reviewerName, setReviewerName] = useState<string>("agency_reviewer");
  const [edits, setEdits] = useState<Record<string, DraftEditState>>({});

  const [loading, setLoading] = useState(true);
  const [actingId, setActingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadApprovals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchApprovals({ status: statusFilter });
      setItems(res.items);

      const initialEdits: Record<string, DraftEditState> = {};
      for (const app of res.items) {
        if (app.communication) {
          initialEdits[app.id] = {
            subject: app.communication.subject,
            bodyText: app.communication.body_text,
            note: "",
          };
        }
      }
      setEdits(initialEdits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load approvals.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals]);

  function updateEdit(id: string, patch: Partial<DraftEditState>) {
    setEdits((prev) => ({
      ...prev,
      [id]: {
        subject: prev[id]?.subject ?? "",
        bodyText: prev[id]?.bodyText ?? "",
        note: prev[id]?.note ?? "",
        ...patch,
      },
    }));
  }

  async function handleApprove(approval: Approval) {
    setActingId(approval.id);
    setError(null);
    setBanner(null);
    try {
      const draft = edits[approval.id];
      await approveRequest(approval.id, {
        reviewed_by: reviewerName.trim() || "agency_reviewer",
        decision_note: draft?.note.trim() || undefined,
        edited_subject: draft?.subject.trim() || undefined,
        edited_body_text: draft?.bodyText.trim() || undefined,
      });
      setBanner(
        `Approved draft for ${approval.communication?.recipient_email || approval.entity_id}.`
      );
      await loadApprovals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to approve request.");
    } finally {
      setActingId(null);
    }
  }

  async function handleReject(approval: Approval) {
    setActingId(approval.id);
    setError(null);
    setBanner(null);
    try {
      const draft = edits[approval.id];
      await rejectRequest(approval.id, {
        reviewed_by: reviewerName.trim() || "agency_reviewer",
        decision_note: draft?.note.trim() || "Rejected during human review",
      });
      setBanner(
        `Rejected draft for ${approval.communication?.recipient_email || approval.entity_id}.`
      );
      await loadApprovals();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reject request.");
    } finally {
      setActingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold tracking-tight text-slate-900">
            <ShieldCheck className="h-6 w-6 text-indigo-600" />
            Human Approval Queue
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review, edit, approve, or reject AI-drafted and templated emails before any message is
            sent.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadApprovals}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link
            href="/dashboard/leads"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Lead CRM
          </Link>
        </div>
      </div>

      {/* Filter Bar & Reviewer Name */}
      <div className="mt-6 flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center">
        <div className="flex flex-wrap gap-2">
          {["pending", "approved", "rejected", "expired", "all"].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold uppercase tracking-wide transition ${
                statusFilter === tab
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="reviewer-name" className="text-xs font-medium text-slate-600">
            Reviewer:
          </label>
          <input
            id="reviewer-name"
            type="text"
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      {banner && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
          <span>{banner}</span>
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Queue List */}
      <div className="mt-6 space-y-5">
        {loading ? (
          <div className="flex items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white py-16 text-sm text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
            Loading approval queue...
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-2xl border border-slate-200 bg-white px-4 py-16 text-center">
            <Inbox className="h-10 w-10 text-slate-300" />
            <h3 className="mt-3 text-base font-semibold text-slate-900">
              No {statusFilter === "all" ? "" : statusFilter} approvals
            </h3>
            <p className="mt-1 max-w-md text-sm text-slate-500">
              Open any lead in the CRM dashboard and generate an AI or template email draft to
              review it here.
            </p>
            <Link
              href="/dashboard/leads"
              className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Go to Lead CRM
            </Link>
          </div>
        ) : (
          items.map((approval) => {
            const comm = approval.communication;
            const draft = edits[approval.id];
            const isPending = approval.status === "pending";
            const isActing = actingId === approval.id;

            return (
              <div
                key={approval.id}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${
                          STATUS_BADGE[approval.status] || STATUS_BADGE.pending
                        }`}
                      >
                        {approval.status}
                      </span>
                      {comm?.ai_generated && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                          <Bot className="h-3.5 w-3.5" />
                          {comm.ai_model || "Gemini AI"}
                        </span>
                      )}
                      <span className="text-xs text-slate-500">
                        Requested by: <strong>{approval.requested_by}</strong>
                      </span>
                    </div>
                    <p className="text-sm text-slate-700">
                      To: <strong>{comm?.recipient_email || "N/A"}</strong>
                    </p>
                  </div>

                  <div className="flex items-center gap-4 text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5" />
                      Expires: {new Date(approval.expires_at).toLocaleString()}
                    </span>
                    {comm && (
                      <Link
                        href={`/dashboard/leads/${comm.lead_id}`}
                        className="font-medium text-indigo-600 hover:text-indigo-800"
                      >
                        View Lead →
                      </Link>
                    )}
                  </div>
                </div>

                {comm && (
                  <div className="mt-4 space-y-4">
                    <div>
                      <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Email Subject
                      </label>
                      <input
                        type="text"
                        disabled={!isPending || isActing}
                        value={draft?.subject ?? comm.subject}
                        onChange={(e) => updateEdit(approval.id, { subject: e.target.value })}
                        className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 disabled:bg-slate-50 disabled:text-slate-600"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Email Body
                      </label>
                      <textarea
                        rows={5}
                        disabled={!isPending || isActing}
                        value={draft?.bodyText ?? comm.body_text}
                        onChange={(e) => updateEdit(approval.id, { bodyText: e.target.value })}
                        className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm leading-relaxed text-slate-900 disabled:bg-slate-50 disabled:text-slate-600"
                      />
                    </div>

                    {isPending ? (
                      <div className="flex flex-col justify-between gap-3 pt-2 sm:flex-row sm:items-center">
                        <input
                          type="text"
                          value={draft?.note ?? ""}
                          onChange={(e) => updateEdit(approval.id, { note: e.target.value })}
                          placeholder="Optional review note (e.g., 'Approved with minor edits')"
                          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder-slate-400"
                        />
                        <div className="flex items-center gap-3">
                          <button
                            type="button"
                            disabled={isActing}
                            onClick={() => handleReject(approval)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-4 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                          >
                            <XCircle className="h-4 w-4" />
                            Reject
                          </button>
                          <button
                            type="button"
                            disabled={isActing}
                            onClick={() => handleApprove(approval)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            {isActing ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <CheckCircle2 className="h-4 w-4" />
                            )}
                            Approve Draft
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="rounded-lg bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
                        Reviewed by <strong>{approval.reviewed_by || "system"}</strong>
                        {approval.decided_at
                          ? ` on ${new Date(approval.decided_at).toLocaleString()}`
                          : ""}
                        {approval.decision_note ? ` — "${approval.decision_note}"` : ""}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
