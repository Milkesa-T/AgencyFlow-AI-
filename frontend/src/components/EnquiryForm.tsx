"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2, AlertCircle, Loader2, ArrowRight } from "lucide-react";
import {
  BudgetRange,
  LeadCreateResponse,
  ServiceInterest,
  UrgencyLevel,
  submitLead,
} from "@/lib/api";

const SERVICE_OPTIONS: { value: ServiceInterest; label: string }[] = [
  { value: "ai_automation", label: "AI & Workflow Automation" },
  { value: "web_development", label: "Full-Stack Web Application" },
  { value: "crm_integration", label: "CRM & API Integration" },
  { value: "ui_ux_design", label: "Product & UI/UX Design" },
  { value: "growth_marketing", label: "Growth & Funnel Optimization" },
  { value: "consulting", label: "Technical Architecture Consulting" },
  { value: "other", label: "Other" },
];

const BUDGET_OPTIONS: { value: BudgetRange; label: string }[] = [
  { value: "under_2k", label: "Under $2,000" },
  { value: "2k_5k", label: "$2,000 – $5,000" },
  { value: "5k_15k", label: "$5,000 – $15,000" },
  { value: "15k_50k", label: "$15,000 – $50,000" },
  { value: "50k_plus", label: "$50,000+" },
  { value: "unsure", label: "Not sure yet" },
];

const URGENCY_OPTIONS: { value: UrgencyLevel; label: string }[] = [
  { value: "low", label: "Exploring (No rush)" },
  { value: "medium", label: "Standard (1–2 months)" },
  { value: "high", label: "Priority (Within 2–4 weeks)" },
  { value: "urgent", label: "Urgent (Immediate start)" },
];

export function EnquiryForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [phone, setPhone] = useState("");
  const [serviceInterest, setServiceInterest] = useState<ServiceInterest>("ai_automation");
  const [budgetRange, setBudgetRange] = useState<BudgetRange>("5k_15k");
  const [urgency, setUrgency] = useState<UrgencyLevel>("medium");
  const [projectDescription, setProjectDescription] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LeadCreateResponse | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);

    if (projectDescription.trim().length < 20) {
      setError("Please describe your project in at least 20 characters so we can qualify it accurately.");
      return;
    }

    setSubmitting(true);
    try {
      const idempotencyKey =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

      const response = await submitLead({
        name: name.trim(),
        email: email.trim(),
        company: company.trim() || undefined,
        phone: phone.trim() || undefined,
        service_interest: serviceInterest,
        budget_range: budgetRange,
        urgency,
        project_description: projectDescription.trim(),
        source: "website_form",
        idempotency_key: idempotencyKey,
      });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to submit your enquiry right now.");
    } finally {
      setSubmitting(false);
    }
  }

  if (result) {
    return (
      <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-8 shadow-sm">
        <div className="flex items-start gap-4">
          <CheckCircle2 className="mt-0.5 h-7 w-7 shrink-0 text-emerald-600" />
          <div className="space-y-3">
            <h3 className="text-xl font-semibold text-slate-900">
              {result.duplicate ? "Enquiry Already Received" : "Enquiry Submitted Successfully"}
            </h3>
            <p className="text-sm leading-relaxed text-slate-700">{result.message}</p>
            <div className="grid grid-cols-1 gap-3 rounded-xl border border-emerald-200/80 bg-white p-4 text-sm sm:grid-cols-3">
              <div>
                <span className="block text-xs font-medium text-slate-500">Initial Score</span>
                <span className="font-semibold text-slate-900">{result.lead.score} / 100</span>
              </div>
              <div>
                <span className="block text-xs font-medium text-slate-500">Category</span>
                <span className="font-semibold uppercase text-indigo-600">
                  {result.lead.category}
                </span>
              </div>
              <div>
                <span className="block text-xs font-medium text-slate-500">Assigned Team</span>
                <span className="font-semibold text-slate-900">{result.lead.assigned_to}</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                href={`/dashboard/leads/${result.lead.id}`}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                View in CRM Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
              <button
                type="button"
                onClick={() => {
                  setResult(null);
                  setName("");
                  setEmail("");
                  setCompany("");
                  setPhone("");
                  setProjectDescription("");
                }}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Submit Another Enquiry
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8"
      noValidate={false}
    >
      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <div>
          <label htmlFor="lead-name" className="mb-1.5 block text-sm font-medium text-slate-700">
            Full Name <span className="text-rose-500">*</span>
          </label>
          <input
            id="lead-name"
            type="text"
            required
            minLength={2}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Sarah Jenkins"
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </div>

        <div>
          <label htmlFor="lead-email" className="mb-1.5 block text-sm font-medium text-slate-700">
            Work Email <span className="text-rose-500">*</span>
          </label>
          <input
            id="lead-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="sarah@company.com"
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </div>

        <div>
          <label htmlFor="lead-company" className="mb-1.5 block text-sm font-medium text-slate-700">
            Company
          </label>
          <input
            id="lead-company"
            type="text"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            placeholder="Acme Logistics"
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </div>

        <div>
          <label htmlFor="lead-phone" className="mb-1.5 block text-sm font-medium text-slate-700">
            Phone (optional)
          </label>
          <input
            id="lead-phone"
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+1 555 0199"
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <div>
          <label htmlFor="lead-service" className="mb-1.5 block text-sm font-medium text-slate-700">
            Service Needed <span className="text-rose-500">*</span>
          </label>
          <select
            id="lead-service"
            value={serviceInterest}
            onChange={(e) => setServiceInterest(e.target.value as ServiceInterest)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            {SERVICE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="lead-budget" className="mb-1.5 block text-sm font-medium text-slate-700">
            Estimated Budget <span className="text-rose-500">*</span>
          </label>
          <select
            id="lead-budget"
            value={budgetRange}
            onChange={(e) => setBudgetRange(e.target.value as BudgetRange)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            {BUDGET_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="lead-urgency" className="mb-1.5 block text-sm font-medium text-slate-700">
            Timeline / Urgency <span className="text-rose-500">*</span>
          </label>
          <select
            id="lead-urgency"
            value={urgency}
            onChange={(e) => setUrgency(e.target.value as UrgencyLevel)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            {URGENCY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label htmlFor="lead-description" className="mb-1.5 block text-sm font-medium text-slate-700">
          Project Details & Goals <span className="text-rose-500">*</span>
        </label>
        <textarea
          id="lead-description"
          required
          minLength={20}
          rows={4}
          value={projectDescription}
          onChange={(e) => setProjectDescription(e.target.value)}
          placeholder="Tell us about your goals, current tools, and what success looks like..."
          className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
        />
        <p className="mt-1 text-xs text-slate-500">Minimum 20 characters.</p>
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Submitting & Qualifying...
          </>
        ) : (
          <>
            Submit Project Enquiry
            <ArrowRight className="h-4 w-4" />
          </>
        )}
      </button>
    </form>
  );
}
