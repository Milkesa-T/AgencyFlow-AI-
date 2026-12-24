import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-slate-500 sm:flex-row sm:px-6 lg:px-8">
        <p>© {new Date().getFullYear()} AgencyFlow AI — Intelligent Agency Operations Platform</p>
        <div className="flex items-center gap-6">
          <Link href="/#features" className="hover:text-slate-900">
            Features
          </Link>
          <Link href="/contact" className="hover:text-slate-900">
            Enquiry Form
          </Link>
          <Link href="/dashboard/leads" className="hover:text-slate-900">
            CRM Dashboard
          </Link>
        </div>
      </div>
    </footer>
  );
}
