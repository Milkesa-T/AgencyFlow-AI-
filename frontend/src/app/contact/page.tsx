import { EnquiryForm } from "@/components/EnquiryForm";

export default function ContactPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="mb-8">
        <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
          Project Enquiry
        </span>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
          Tell us about your project
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Share your goals, budget, and timeline. Our automated qualification pipeline will route
          your enquiry to the right specialist team.
        </p>
      </div>
      <EnquiryForm />
    </div>
  );
}
