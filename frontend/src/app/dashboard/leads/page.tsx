"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowUpRight,
  Flame,
  Inbox,
  Loader2,
  RefreshCw,
  Search,
  Sparkles,
  Users,
} from "lucide-react";
import { Lead, LeadListResponse, LeadStatus, fetchLeads, updateLeadStatus } from "@/lib/api";

const CATEGORY_BADGE: Record<string, string> = {
  hot: "bg-rose-100 text-rose-700 border-rose-200",
  warm: "bg-amber-100 text-amber-800 border-amber-200",
  cold: "bg-sky-100 text-sky-700 border-sky-200",
  unqualified: "bg-slate-100 text-slate-600 border-slate-200",
};

const ANALYSIS_BADGE: Record<string, string> = {
  completed: "bg-emerald-100 text-emerald-700",
  processing: "bg-indigo-100 text-indigo-700",
  pending: "bg-slate-100 text-slate-600",
  pending_retry: "bg-amber-100 text-amber-800",
};

export default function LeadsDashboardPage() {
  const [data, setData] = useState<LeadListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [category, setCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const loadLeads = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchLeads({ category, status: statusFilter, search });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load leads.");
    } finally {
      setLoading(false);
    }
  }, [category, statusFilter, search]);

  useEffect(() => {
    loadLeads();
  }, [loadLeads]);

  async function handleStatusChange(leadId: string, newStatus: LeadStatus) {
    setUpdatingId(leadId);
    try {
      await updateLeadStatus(leadId, newStatus);
      await loadLeads();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update lead status.");
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Lead CRM Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            Review inbound enquiries, deterministic scores, and Gemini-extracted requirements.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadLeads}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link
            href="/contact"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            New Enquiry
          </Link>
        </div>
      </div>

      {/* KPI Summary */}
      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Total Leads</span>
            <Users className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">{data?.summary.total ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Hot Leads</span>
            <Flame className="h-4 w-4 text-rose-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-rose-600">{data?.summary.hot ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Warm Leads</span>
            <Sparkles className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-amber-600">{data?.summary.warm ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-medium uppercase tracking-wider">Pending AI</span>
            <Loader2 className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {data?.summary.pending_analysis ?? 0}
          </p>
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
            placeholder="Search by name, email, company, or description..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          aria-label="Filter by category"
        >
          <option value="all">All Categories</option>
          <option value="hot">Hot</option>
          <option value="warm">Warm</option>
          <option value="cold">Cold</option>
          <option value="unqualified">Unqualified</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          aria-label="Filter by status"
        >
          <option value="all">All Statuses</option>
          <option value="new">New</option>
          <option value="qualified">Qualified</option>
          <option value="contacted">Contacted</option>
          <option value="nurture">Nurture</option>
          <option value="disqualified">Disqualified</option>
        </select>
      </div>

      {/* Error State */}
      {error && (
        <div className="mt-6 flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Table / Empty / Loading */}
      <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="flex items-center justify-center gap-3 py-16 text-sm text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
            Loading leads...
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-4 py-16 text-center">
            <Inbox className="h-10 w-10 text-slate-300" />
            <h3 className="mt-3 text-base font-semibold text-slate-900">No leads found</h3>
            <p className="mt-1 max-w-sm text-sm text-slate-500">
              Submit a test enquiry from the public form or adjust your search filters.
            </p>
            <Link
              href="/contact"
              className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Submit Enquiry
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Lead</th>
                  <th className="px-5 py-3.5">Service & Budget</th>
                  <th className="px-5 py-3.5">Score</th>
                  <th className="px-5 py-3.5">AI Analysis</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {data.items.map((lead: Lead) => (
                  <tr key={lead.id} className="hover:bg-slate-50/80">
                    <td className="px-5 py-4">
                      <div className="font-medium text-slate-900">{lead.name}</div>
                      <div className="text-xs text-slate-500">
                        {lead.email}
                        {lead.company ? ` · ${lead.company}` : ""}
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <div className="font-medium text-slate-800">
                        {lead.service_interest.replace(/_/g, " ")}
                      </div>
                      <div className="text-xs text-slate-500">
                        Budget: {lead.budget_range.replace(/_/g, " ")} · Urgency: {lead.urgency}
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900">{lead.score}</span>
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${
                            CATEGORY_BADGE[lead.category] || CATEGORY_BADGE.unqualified
                          }`}
                        >
                          {lead.category}
                        </span>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          ANALYSIS_BADGE[lead.analysis_status] || ANALYSIS_BADGE.pending
                        }`}
                      >
                        {lead.analysis_status.replace(/_/g, " ")}
                      </span>
                      {lead.analysis && (
                        <div className="mt-1 text-xs text-slate-500">
                          AI conf: {Math.round(lead.analysis.ai_confidence * 100)}%
                        </div>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <select
                        value={lead.status}
                        disabled={updatingId === lead.id}
                        onChange={(e) =>
                          handleStatusChange(lead.id, e.target.value as LeadStatus)
                        }
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
                        aria-label={`Status for ${lead.name}`}
                      >
                        <option value="new">New</option>
                        <option value="qualified">Qualified</option>
                        <option value="contacted">Contacted</option>
                        <option value="nurture">Nurture</option>
                        <option value="disqualified">Disqualified</option>
                      </select>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        href={`/dashboard/leads/${lead.id}`}
                        className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-800"
                      >
                        Inspect
                        <ArrowUpRight className="h-4 w-4" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
