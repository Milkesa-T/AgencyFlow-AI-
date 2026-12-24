import Link from "next/link";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Database,
  ShieldCheck,
  Workflow,
  Zap,
} from "lucide-react";
import { EnquiryForm } from "@/components/EnquiryForm";

const FEATURES = [
  {
    icon: Zap,
    title: "Instant Lead Capture",
    description:
      "Validated enquiry forms with idempotency keys so duplicate submissions never pollute your pipeline.",
  },
  {
    icon: Bot,
    title: "Gemini Requirement Extraction",
    description:
      "n8n orchestrates Google Gemini to extract structured service needs, budget tiers, and missing details.",
  },
  {
    icon: ShieldCheck,
    title: "Deterministic Lead Scoring",
    description:
      "Transparent, rule-based Python scoring separates business priority from AI confidence.",
  },
  {
    icon: Workflow,
    title: "Resilient n8n Automation",
    description:
      "Asynchronous webhooks with retry-safe persistence ensure zero lost leads even during downtime.",
  },
  {
    icon: Database,
    title: "PostgreSQL System of Record",
    description:
      "Every enquiry, AI extraction, and status change is persisted with full audit history.",
  },
  {
    icon: CheckCircle2,
    title: "Human-in-the-Loop Control",
    description:
      "Built for agencies that want AI speed without sacrificing human oversight and brand quality.",
  },
];

const STEPS = [
  {
    step: "01",
    title: "Prospect Submits Enquiry",
    description: "Validated by Next.js & Pydantic, stored in PostgreSQL with an idempotency guard.",
  },
  {
    step: "02",
    title: "n8n + Gemini Analyze",
    description:
      "n8n triggers Gemini to extract structured requirements, risks, and missing info safely.",
  },
  {
    step: "03",
    title: "Score, Route & Notify",
    description:
      "FastAPI computes a deterministic 0–100 score, assigns the right team, and displays it in the CRM.",
  },
];

export default function HomePage() {
  return (
    <div>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-semibold text-indigo-700">
              Phase 1 Live · Intelligent Lead Acquisition & Qualification
            </span>
            <h1 className="mt-6 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
              Turn messy client enquiries into{" "}
              <span className="text-indigo-600">qualified pipeline</span> automatically.
            </h1>
            <p className="mt-6 text-lg leading-relaxed text-slate-600">
              AgencyFlow AI combines Next.js, FastAPI, PostgreSQL, n8n, and Google Gemini to
              capture, validate, extract, score, and route inbound agency leads—with zero lost
              submissions.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
              <Link
                href="#enquiry"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
              >
                Submit a Test Enquiry
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/dashboard/leads"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                Open Lead CRM Dashboard
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Engineered for real agency operations
          </h2>
          <p className="mt-3 text-sm text-slate-600 sm:text-base">
            Every layer has clear boundaries: AI assists with extraction, while your backend enforces
            deterministic rules.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feat) => {
            const Icon = feat.icon;
            return (
              <div
                key={feat.title}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:border-indigo-200 hover:shadow-md"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-slate-900">{feat.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{feat.description}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-y border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              How Lead Qualification Works
            </h2>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
            {STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-6"
              >
                <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">
                  Step {item.step}
                </span>
                <h3 className="mt-2 text-lg font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Embedded Enquiry Form */}
      <section id="enquiry" className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="mb-8 text-center">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Start a Project with AgencyFlow
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Submit an enquiry below to see real-time validation, deterministic scoring, and CRM
            persistence in action.
          </p>
        </div>
        <EnquiryForm />
      </section>
    </div>
  );
}
