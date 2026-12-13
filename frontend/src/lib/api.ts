import { supabase } from './supabase'

function resolveApiBase(): string {
  const isLocalHost =
    typeof window !== 'undefined' &&
    (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
  const envBase = (import.meta.env.VITE_API_BASE_URL || '').trim()
  if (!isLocalHost) {
    if (!envBase || /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?/i.test(envBase)) {
      return ''
    }
    return envBase.replace(/\/$/, '')
  }
  return (envBase || 'http://localhost:8000').replace(/\/$/, '')
}

const API_BASE = resolveApiBase()

export interface Campaign {
  id: string
  user_id: string
  brand_name: string
  title: string
  brief_markdown: string
  is_demo: boolean
  created_at: string
}

export interface ScopeRow {
  id: string
  scope_code: string
  country: string
  region?: string | null
  audience: string
  platform: string
  channel: string
  eligible: number
  max_spend_usd?: number | null
}

export interface AdRow {
  id: string
  ad_code: string
  brand: string
  ad_source: 'campaign' | 'peer'
  ad_copy?: string | null
  cta?: string | null
  media_paths: string[]
}

export interface DeliveryRow {
  id: string
  delivery_code: string
  scope_code: string
  ad_code: string
  delivery_date: string
  impressions: number
  clicks: number
  spend_usd: number
}

export interface OutcomeReportRow {
  id: string
  report_code: string
  delivery_code: string
  event: string
  stage: 'funnel' | 'outcome'
  count?: number | null
  reported_on: string
  settles_on?: string | null
}

export interface SecondaryReportRow {
  id: string
  report_code: string
  delivery_code: string
  metric: string
  numerator?: number | null
  denominator?: number | null
  window_days: number
  reported_on: string
  settles_on?: string | null
}

export interface AdLimitRow {
  id: string
  limit_code: string
  scope_code: string
  ad_code: string
  max_spend_usd?: number | null
  remaining_capacity?: number | null
  effective_on: string
  reported_on: string
  reason: string
}

export interface CampaignDetailResponse {
  campaign: Campaign
  scopes: ScopeRow[]
  ads: AdRow[]
  ad_limits: AdLimitRow[]
  deliveries: DeliveryRow[]
  outcome_reports: OutcomeReportRow[]
  secondary_reports: SecondaryReportRow[]
  ab_tests: Record<string, unknown>[]
  video_segments: Record<string, unknown>[]
}

export interface AllocationItem {
  ad_variant_id: string
  scope: { scope_id: string }
  allocation_usd: number
}

export type MetricStatus = 'confirmed' | 'pending' | 'unavailable' | 'partial_window' | 'projected'

export interface DecisionMetricItem {
  ad_variant_id: string
  scope: { scope_id: string }
  spend_usd?: number | null
  qualifying_outcomes?: number | null
  primary: {
    name: string
    status: MetricStatus
    value: number | null
    unit: string
  }
  secondary: {
    name: string
    status: MetricStatus
    value: number | null
    unit: string
    operator: string
    limit: number
    meets_limit: boolean | null
    numerator?: number | null
    denominator?: number | null
  }
}

export interface CreativeRecommendationItem {
  ad_variant_id?: string | null
  element: string
  proposed_change: string
  reference?: string | null
  reason?: string | null
  source_id?: string | null
}

export interface ComparisonItem {
  status: 'analyzed' | 'proposed'
  comparison_id?: string | null
  arms: string[]
  varied: string[]
  held_fixed: string[]
  finding?: string | null
  decision_rule?: string | null
  estimated_cost_usd?: number | null
  available_for_test_usd?: number | null
  fits_budget?: boolean | null
  fits_deadline?: boolean | null
}

export interface EvidenceRefItem {
  source_id: string
  detail: string
}

export interface CampaignPlanOutput {
  case_id: string
  allocations_json: AllocationItem[]
  unallocated_budget_usd: number
  decision_metrics_json: DecisionMetricItem[]
  creative_recommendations_json: CreativeRecommendationItem[]
  comparisons_json: ComparisonItem[]
  evidence_refs_json: EvidenceRefItem[]
  rationale: string
}

export interface EvalSummary {
  verdict: 'PASS' | 'WARN' | 'FAIL'
  evidence_ok: boolean
  reasoning_ok: boolean
  decision_ok: boolean
  guardrail_intervened: boolean
  notes: string[]
}

export interface AgentTrace {
  case_id: string
  model: string
  iterations: number
  status: string
  error?: string | null
  constraint_violations_corrected: string[]
  token_usage: {
    model: string
    model_calls: number
    input_tokens: number
    output_tokens: number
    total_tokens: number
  }
  tool_calls: Array<{
    iteration: number
    tool_name: string
    arguments: Record<string, unknown>
    success: boolean
    result_summary: string
  }>
}

export interface DecisionRunRecord {
  id: string
  campaign_id: string
  request_payload: {
    case_id: string
    question: string
    as_of: string
    decision_deadline: string
    budget_usd: number
    objective: 'cost_per_outcome' | 'max_confirmed_outcomes' | 'net_value'
    success_event: string
    outcome_value_usd?: number | null
    incentive_cost_usd?: number | null
    secondary_metric: string
    secondary_operator: '<=' | '>=' | '<' | '>'
    secondary_limit_pct: number
  }
  plan_output: CampaignPlanOutput
  eval_summary: EvalSummary
  trace_payload: AgentTrace
  created_at: string
}

export interface DemoPreset {
  question: string
  as_of: string
  decision_deadline: string
  budget_usd: number
  objective: 'cost_per_outcome' | 'max_confirmed_outcomes' | 'net_value'
  success_event: string
  outcome_value_usd?: number | null
  incentive_cost_usd?: number | null
  secondary_metric: string
  secondary_operator: '<=' | '>=' | '<' | '>'
  secondary_limit_pct: number
}

async function getAuthHeaders(extraHeaders?: Record<string, string>): Promise<Record<string, string>> {
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  const headers: Record<string, string> = { ...(extraHeaders || {}) }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

async function handleResponse<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let message = `Request failed (${resp.status})`
    try {
      const body = await resp.json()
      if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
      }
    } catch {
      const txt = await resp.text()
      if (txt) message = txt
    }
    throw new Error(message)
  }
  return resp.json() as Promise<T>
}

export const api = {
  async health(): Promise<Record<string, unknown>> {
    const resp = await fetch(`${API_BASE}/api/health`)
    return handleResponse(resp)
  },

  async getDemoPresets(): Promise<{ presets: Record<string, DemoPreset> }> {
    const resp = await fetch(`${API_BASE}/api/demo/presets`)
    return handleResponse(resp)
  },

  async seedDemos(): Promise<{ campaigns: Campaign[] }> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/demo/seed`, { method: 'POST', headers })
    return handleResponse(resp)
  },

  async listCampaigns(): Promise<{ campaigns: Campaign[] }> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/campaigns`, { headers })
    return handleResponse(resp)
  },

  async createCampaign(payload: {
    brand_name: string
    title: string
    brief_markdown: string
    seed_starter_data?: boolean
  }): Promise<{
    campaign: Campaign
    starter_meta?: {
      recommended_as_of: string
      recommended_deadline: string
      recommended_budget_usd: number
      recommended_success_event: string
      recommended_secondary_metric: string
      recommended_secondary_limit_pct: number
    } | null
  }> {
    const headers = await getAuthHeaders({ 'Content-Type': 'application/json' })
    const resp = await fetch(`${API_BASE}/api/campaigns`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    })
    return handleResponse(resp)
  },

  async generateStarterData(campaignId: string): Promise<{
    status: string
    campaign_id: string
    recommended_as_of: string
    recommended_deadline: string
    recommended_budget_usd: number
    recommended_success_event: string
    recommended_secondary_metric: string
    recommended_secondary_limit_pct: number
  }> {
    const headers = await getAuthHeaders()
    const resp = await fetch(
      `${API_BASE}/api/campaigns/${encodeURIComponent(campaignId)}/generate-starter-data`,
      {
        method: 'POST',
        headers,
      },
    )
    return handleResponse(resp)
  },

  async updateCampaign(
    campaignId: string,
    payload: { brand_name?: string; title?: string; brief_markdown?: string },
  ): Promise<{ campaign: Campaign }> {
    const headers = await getAuthHeaders({ 'Content-Type': 'application/json' })
    const resp = await fetch(`${API_BASE}/api/campaigns/${campaignId}`, {
      method: 'PATCH',
      headers,
      body: JSON.stringify(payload),
    })
    return handleResponse(resp)
  },

  async getCampaignDetail(campaignId: string): Promise<CampaignDetailResponse> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/campaigns/${campaignId}`, { headers })
    return handleResponse(resp)
  },

  async deleteCampaign(campaignId: string): Promise<{ status: string }> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/campaigns/${campaignId}`, {
      method: 'DELETE',
      headers,
    })
    return handleResponse(resp)
  },

  async addRecord(
    campaignId: string,
    endpoint: 'scopes' | 'ads' | 'deliveries' | 'outcomes' | 'secondary' | 'limits',
    payload: Record<string, unknown>,
  ): Promise<Record<string, unknown>> {
    const headers = await getAuthHeaders({ 'Content-Type': 'application/json' })
    const resp = await fetch(`${API_BASE}/api/campaigns/${campaignId}/${endpoint}`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    })
    return handleResponse(resp)
  },

  async importCsv(
    campaignId: string,
    kind: string,
    file: File,
  ): Promise<{ table: string; imported_count: number }> {
    const headers = await getAuthHeaders()
    const form = new FormData()
    form.append('kind', kind)
    form.append('file', file)
    const resp = await fetch(`${API_BASE}/api/campaigns/${campaignId}/import-csv`, {
      method: 'POST',
      headers,
      body: form,
    })
    return handleResponse(resp)
  },

  async uploadAdCreative(
    campaignId: string,
    adCode: string,
    file: File,
  ): Promise<{ ad: AdRow; storage_path: string }> {
    const headers = await getAuthHeaders()
    const form = new FormData()
    form.append('file', file)
    const resp = await fetch(
      `${API_BASE}/api/campaigns/${campaignId}/ads/${encodeURIComponent(adCode)}/media`,
      {
        method: 'POST',
        headers,
        body: form,
      },
    )
    return handleResponse(resp)
  },

  getTemplateUrl(kind: string): string {
    return `${API_BASE}/api/templates/${kind}`
  },

  async runDecision(
    payload: {
      campaign_id: string
      question: string
      as_of: string
      decision_deadline: string
      budget_usd: number
      objective: 'cost_per_outcome' | 'max_confirmed_outcomes' | 'net_value'
      success_event: string
      outcome_value_usd?: number | null
      incentive_cost_usd?: number | null
      secondary_metric: string
      secondary_operator: '<=' | '>=' | '<' | '>'
      secondary_limit_pct: number
      model_name?: string | null
    },
    customGeminiKey?: string,
  ): Promise<{
    decision_run: DecisionRunRecord
    plan: CampaignPlanOutput
    eval_summary: EvalSummary
    trace: AgentTrace
  }> {
    const extra: Record<string, string> = { 'Content-Type': 'application/json' }
    if (customGeminiKey && customGeminiKey.trim()) {
      extra['X-Gemini-Api-Key'] = customGeminiKey.trim()
    }
    const headers = await getAuthHeaders(extra)
    const resp = await fetch(`${API_BASE}/api/decisions/run`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    })
    return handleResponse(resp)
  },

  async listDecisions(campaignId?: string): Promise<{ decisions: DecisionRunRecord[] }> {
    const headers = await getAuthHeaders()
    const qs = campaignId ? `?campaign_id=${encodeURIComponent(campaignId)}` : ''
    const resp = await fetch(`${API_BASE}/api/decisions${qs}`, { headers })
    return handleResponse(resp)
  },

  async getDecisionDetail(runId: string): Promise<{ decision_run: DecisionRunRecord }> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/decisions/${runId}`, { headers })
    return handleResponse(resp)
  },

  async downloadDecisionCsv(runId: string, filename = 'decision.csv'): Promise<void> {
    const headers = await getAuthHeaders()
    const resp = await fetch(`${API_BASE}/api/decisions/${runId}/export-csv`, { headers })
    if (!resp.ok) {
      throw new Error(`CSV download failed (${resp.status})`)
    }
    const blob = await resp.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
}
