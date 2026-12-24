const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export type ServiceInterest =
  | "web_development"
  | "ai_automation"
  | "crm_integration"
  | "ui_ux_design"
  | "growth_marketing"
  | "consulting"
  | "other";

export type BudgetRange =
  | "under_2k"
  | "2k_5k"
  | "5k_15k"
  | "15k_50k"
  | "50k_plus"
  | "unsure";

export type UrgencyLevel = "low" | "medium" | "high" | "urgent";

export type LeadStatus = "new" | "qualified" | "contacted" | "nurture" | "disqualified";

export interface LeadAnalysis {
  id: string;
  requested_service: string;
  budget_tier: string;
  estimated_budget: number | null;
  urgency_level: string;
  summary: string;
  key_requirements: string[];
  missing_info: string[];
  ai_confidence: number;
  raw_model: string | null;
  created_at: string;
}

export interface LeadActivity {
  id: string;
  event_type: string;
  description: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface Lead {
  id: string;
  name: string;
  email: string;
  company: string | null;
  phone: string | null;
  service_interest: ServiceInterest;
  budget_range: BudgetRange;
  urgency: UrgencyLevel;
  project_description: string;
  source: string;
  status: LeadStatus;
  analysis_status: string;
  score: number;
  score_breakdown: Record<string, number> | null;
  category: "hot" | "warm" | "cold" | "unqualified";
  assigned_to: string | null;
  acknowledgement_sent: boolean;
  agent_notified: boolean;
  created_at: string;
  updated_at: string;
  analysis: LeadAnalysis | null;
}

export interface LeadDetail extends Lead {
  activities: LeadActivity[];
}

export interface LeadCreatePayload {
  name: string;
  email: string;
  company?: string;
  phone?: string;
  service_interest: ServiceInterest;
  budget_range: BudgetRange;
  urgency: UrgencyLevel;
  project_description: string;
  source?: string;
  idempotency_key?: string;
}

export interface LeadCreateResponse {
  lead: Lead;
  duplicate: boolean;
  message: string;
}

export interface LeadListResponse {
  items: Lead[];
  total: number;
  summary: {
    total: number;
    hot: number;
    warm: number;
    pending_analysis: number;
  };
}

async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((err: { loc?: string[]; msg?: string }) =>
          `${err.loc?.slice(1).join(".") || "field"}: ${err.msg || "invalid"}`
        )
        .join("; ");
    }
  } catch {
    // Fallback below
  }
  return `Request failed with status ${res.status}`;
}

export async function submitLead(payload: LeadCreatePayload): Promise<LeadCreateResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchLeads(params?: {
  category?: string;
  status?: string;
  search?: string;
}): Promise<LeadListResponse> {
  const query = new URLSearchParams();
  if (params?.category && params.category !== "all") query.set("category", params.category);
  if (params?.status && params.status !== "all") query.set("status", params.status);
  if (params?.search) query.set("search", params.search);

  const qs = query.toString();
  const res = await fetch(`${API_BASE_URL}/api/v1/leads${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchLeadDetail(id: string): Promise<LeadDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${id}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function updateLeadStatus(id: string, status: LeadStatus): Promise<Lead> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${id}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}
