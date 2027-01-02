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

// ==========================================
// Phase 2: Communications, Templates & Approvals
// ==========================================

export type CommunicationStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "rejected"
  | "sending"
  | "sent"
  | "failed";

export interface CommunicationLog {
  id: string;
  lead_id: string;
  channel: "email";
  direction: "outbound" | "inbound";
  status: CommunicationStatus;
  recipient_email: string;
  sender_email: string | null;
  subject: string;
  body_text: string;
  body_html: string | null;
  ai_generated: boolean;
  ai_model: string | null;
  provider_message_id: string | null;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export type ApprovalStatus = "pending" | "approved" | "rejected" | "expired" | "cancelled";

export interface ApprovalCommunicationPreview {
  id: string;
  lead_id: string;
  recipient_email: string;
  subject: string;
  body_text: string;
  status: CommunicationStatus;
  ai_generated: boolean;
  ai_model: string | null;
}

export interface Approval {
  id: string;
  entity_type: "communication" | "proposal";
  entity_id: string;
  communication_id: string | null;
  status: ApprovalStatus;
  requested_by: string;
  reviewed_by: string | null;
  decision_note: string | null;
  expires_at: string;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
  communication: ApprovalCommunicationPreview | null;
}

export interface EmailTemplate {
  id: string;
  slug: string;
  name: string;
  category: "initial_response" | "follow_up" | "meeting_invite" | "proposal" | "general";
  subject_template: string;
  body_template: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export async function draftEmailForLead(
  leadId: string,
  payload: { tone?: "professional" | "friendly" | "concise"; goal?: string } = {}
): Promise<CommunicationLog> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/draft-email`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchLeadCommunications(
  leadId: string
): Promise<{ items: CommunicationLog[]; total: number }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/communications`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchApprovals(params?: {
  status?: string;
}): Promise<{ items: Approval[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.status && params.status !== "all") query.set("status", params.status);
  const qs = query.toString();
  const res = await fetch(`${API_BASE_URL}/api/v1/approvals${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function approveRequest(
  approvalId: string,
  payload: {
    reviewed_by?: string;
    decision_note?: string;
    edited_subject?: string;
    edited_body_text?: string;
  }
): Promise<Approval> {
  const res = await fetch(`${API_BASE_URL}/api/v1/approvals/${approvalId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function rejectRequest(
  approvalId: string,
  payload: { reviewed_by?: string; decision_note?: string }
): Promise<Approval> {
  const res = await fetch(`${API_BASE_URL}/api/v1/approvals/${approvalId}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchTemplates(
  activeOnly = true
): Promise<{ items: EmailTemplate[]; total: number }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/templates?active_only=${activeOnly}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function renderTemplateForLead(
  templateId: string,
  leadId: string
): Promise<{
  template_id: string;
  lead_id: string;
  subject: string;
  body_text: string;
  communication_id: string | null;
}> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/templates/${templateId}/render-for-lead/${leadId}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ save_as_draft: true }),
    }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export interface CommunicationListResponse {
  items: CommunicationLog[];
  total: number;
  summary: {
    total: number;
    sent: number;
    pending_approval: number;
    failed: number;
  } | null;
}

export interface CommunicationAuditResponse {
  communication: CommunicationLog;
  approvals: {
    id: string;
    status: string;
    requested_by: string;
    reviewed_by: string | null;
    decision_note: string | null;
    decided_at: string | null;
    created_at: string;
  }[];
  events: LeadActivity[];
}

export async function fetchAllCommunications(params?: {
  status?: string;
  search?: string;
}): Promise<CommunicationListResponse> {
  const query = new URLSearchParams();
  if (params?.status && params.status !== "all") query.set("status", params.status);
  if (params?.search) query.set("search", params.search);
  const qs = query.toString();
  const res = await fetch(`${API_BASE_URL}/api/v1/communications${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchCommunicationAudit(
  communicationId: string
): Promise<CommunicationAuditResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/communications/${communicationId}/audit`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function sendApprovedCommunication(
  communicationId: string
): Promise<CommunicationLog> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/communications/${communicationId}/send`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export type FollowUpStatus =
  | "scheduled"
  | "processing"
  | "completed"
  | "cancelled"
  | "skipped"
  | "failed";

export interface FollowUpTask {
  id: string;
  lead_id: string;
  communication_id: string | null;
  template_id: string | null;
  sequence_number: number;
  channel: "email";
  status: FollowUpStatus;
  scheduled_for: string;
  note: string | null;
  cancelled_reason: string | null;
  executed_at: string | null;
  created_at: string;
  updated_at: string;
}

export async function fetchLeadFollowUps(
  leadId: string
): Promise<{ items: FollowUpTask[]; total: number }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/follow-ups`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function scheduleLeadFollowUp(
  leadId: string,
  payload: { scheduled_for: string; sequence_number?: number; note?: string }
): Promise<FollowUpTask> {
  const res = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/follow-ups`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function rescheduleFollowUp(
  followUpId: string,
  payload: { scheduled_for: string; note?: string }
): Promise<FollowUpTask> {
  const res = await fetch(`${API_BASE_URL}/api/v1/follow-ups/${followUpId}/reschedule`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function cancelFollowUp(
  followUpId: string,
  reason = "Cancelled by agency staff"
): Promise<FollowUpTask> {
  const res = await fetch(`${API_BASE_URL}/api/v1/follow-ups/${followUpId}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}
