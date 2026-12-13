import React, { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Sparkles, KeyRound, Play, Wand2, AlertTriangle, CheckCircle2, Wrench } from 'lucide-react'
import {
  api,
  Campaign,
  CampaignDetailResponse,
  CampaignPlanOutput,
  EvalSummary,
  AgentTrace,
  DemoPreset,
} from '../lib/api'
import { DecisionResultPanel } from '../components/DecisionResultPanel'

function addDaysIso(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`)
  if (Number.isNaN(d.getTime())) return isoDate
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

export const DecisionStudioPage: React.FC = () => {
  const [searchParams] = useSearchParams()
  const initialCampId = searchParams.get('campaign') || ''
  const initialRunId = searchParams.get('run') || ''

  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [presets, setPresets] = useState<Record<string, DemoPreset>>({})
  const [selectedCampaignId, setSelectedCampaignId] = useState(initialCampId)
  const [campaignDetail, setCampaignDetail] = useState<CampaignDetailResponse | null>(null)
  const [populatingData, setPopulatingData] = useState(false)

  const todayIso = new Date().toISOString().slice(0, 10)
  const [question, setQuestion] = useState(
    'Allocate our upcoming budget across the best-performing eligible placements while respecting all spend caps and quality guardrails, recommend creative copy improvements, and propose our next controlled A/B test.',
  )
  const [asOf, setAsOf] = useState(todayIso)
  const [decisionDeadline, setDecisionDeadline] = useState(addDaysIso(todayIso, 8))
  const [budgetUsd, setBudgetUsd] = useState('350')
  const [objective, setObjective] = useState<
    'cost_per_outcome' | 'max_confirmed_outcomes' | 'net_value'
  >('cost_per_outcome')
  const [successEvent, setSuccessEvent] = useState('purchase')
  const [outcomeValueUsd, setOutcomeValueUsd] = useState('')
  const [incentiveCostUsd, setIncentiveCostUsd] = useState('')
  const [secondaryMetric, setSecondaryMetric] = useState('refund_rate')
  const [secondaryOperator, setSecondaryOperator] = useState<'<=' | '>=' | '<' | '>'>('<=')
  const [secondaryLimitPct, setSecondaryLimitPct] = useState('8.0')

  const [showByok, setShowByok] = useState(false)
  const [customGeminiKey, setCustomGeminiKey] = useState('')

  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [infoBanner, setInfoBanner] = useState<string | null>(null)

  const [activeRunId, setActiveRunId] = useState<string | undefined>(undefined)
  const [resultBudget, setResultBudget] = useState<number>(350)
  const [resultPlan, setResultPlan] = useState<CampaignPlanOutput | null>(null)
  const [resultEval, setResultEval] = useState<EvalSummary | null>(null)
  const [resultTrace, setResultTrace] = useState<AgentTrace | undefined>(undefined)

  const syncInputsWithCampaign = async (
    campId: string,
    campList: Campaign[],
    presetMap: Record<string, DemoPreset>,
    applyDefaults = true,
  ) => {
    if (!campId) {
      setCampaignDetail(null)
      return
    }
    try {
      const detail = await api.getCampaignDetail(campId)
      setCampaignDetail(detail)
      if (!applyDefaults) return

      const camp = campList.find((c) => c.id === campId) || detail.campaign
      const p = presetMap[camp.brand_name]
      if (p) {
        setQuestion(p.question)
        setAsOf(p.as_of)
        setDecisionDeadline(p.decision_deadline)
        setBudgetUsd(String(p.budget_usd))
        setObjective(p.objective)
        setSuccessEvent(p.success_event)
        setOutcomeValueUsd(
          p.outcome_value_usd !== null && p.outcome_value_usd !== undefined
            ? String(p.outcome_value_usd)
            : '',
        )
        setIncentiveCostUsd(
          p.incentive_cost_usd !== null && p.incentive_cost_usd !== undefined
            ? String(p.incentive_cost_usd)
            : '',
        )
        setSecondaryMetric(p.secondary_metric)
        setSecondaryOperator(p.secondary_operator)
        setSecondaryLimitPct(String(p.secondary_limit_pct))
        return
      }

      // Custom campaign: auto-detect actual event names, guardrail metrics, and latest report date!
      const outcomeEvents = Array.from(
        new Set(
          detail.outcome_reports
            .filter((o) => o.stage === 'outcome')
            .map((o) => o.event),
        ),
      )
      if (outcomeEvents.length > 0) {
        setSuccessEvent(outcomeEvents[0])
      }

      const secMetrics = Array.from(new Set(detail.secondary_reports.map((s) => s.metric)))
      if (secMetrics.length > 0) {
        setSecondaryMetric(secMetrics[0])
      }

      const allDates = [
        ...detail.deliveries.map((d) => d.delivery_date),
        ...detail.outcome_reports.map((o) => o.reported_on),
        ...detail.secondary_reports.map((s) => s.reported_on),
        todayIso,
      ].filter(Boolean)
      const latestDate = allDates.sort().slice(-1)[0] || todayIso
      setAsOf(latestDate)
      setDecisionDeadline(addDaysIso(latestDate, 8))
      setQuestion(
        `Analyze ${camp.brand_name} (${camp.title}): allocate our budget across the strongest confirmed placements within spend caps and ${secMetrics[0] || 'refund_rate'} guardrails, explain why risky or pending ads are held back, recommend creative copy improvements, and propose a clean follow-up A/B test.`,
      )
    } catch {
      // Ignore background detail sync error
    }
  }

  useEffect(() => {
    const init = async () => {
      try {
        const [cRes, pRes] = await Promise.all([api.listCampaigns(), api.getDemoPresets()])
        setCampaigns(cRes.campaigns)
        setPresets(pRes.presets)

        if (initialRunId) {
          const rRes = await api.getDecisionDetail(initialRunId)
          const run = rRes.decision_run
          setSelectedCampaignId(run.campaign_id)
          setQuestion(run.request_payload.question)
          setAsOf(run.request_payload.as_of)
          setDecisionDeadline(run.request_payload.decision_deadline)
          setBudgetUsd(String(run.request_payload.budget_usd))
          setObjective(run.request_payload.objective)
          setSuccessEvent(run.request_payload.success_event)
          setSecondaryMetric(run.request_payload.secondary_metric)
          setSecondaryOperator(run.request_payload.secondary_operator)
          setSecondaryLimitPct(String(run.request_payload.secondary_limit_pct))
          setActiveRunId(run.id)
          setResultBudget(Number(run.request_payload.budget_usd))
          setResultPlan(run.plan_output)
          setResultEval(run.eval_summary)
          setResultTrace(run.trace_payload)
          await syncInputsWithCampaign(run.campaign_id, cRes.campaigns, pRes.presets, false)
        } else {
          const targetId = initialCampId || cRes.campaigns[0]?.id || ''
          setSelectedCampaignId(targetId)
          if (targetId) {
            await syncInputsWithCampaign(targetId, cRes.campaigns, pRes.presets, true)
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to initialize Decision Studio')
      }
    }
    void init()
  }, [initialCampId, initialRunId])

  const handleCampaignChange = async (newId: string) => {
    setSelectedCampaignId(newId)
    setInfoBanner(null)
    await syncInputsWithCampaign(newId, campaigns, presets, true)
  }

  const handlePopulateCustomStarter = async () => {
    if (!selectedCampaignId) return
    setPopulatingData(true)
    setError(null)
    try {
      const meta = await api.generateStarterData(selectedCampaignId)
      setAsOf(meta.recommended_as_of)
      setDecisionDeadline(meta.recommended_deadline)
      setBudgetUsd(String(meta.recommended_budget_usd))
      setSuccessEvent(meta.recommended_success_event)
      setSecondaryMetric(meta.recommended_secondary_metric)
      setSecondaryLimitPct(String(meta.recommended_secondary_limit_pct))
      await syncInputsWithCampaign(selectedCampaignId, campaigns, presets, true)
      setInfoBanner(
        'Sample multi-channel ads, deliveries, refund-rate guardrails, and A/B test data populated! Click "Run AI Marketing Copilot" below.',
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to populate sample data')
    } finally {
      setPopulatingData(false)
    }
  }

  const handleRepairDemos = async () => {
    setPopulatingData(true)
    setError(null)
    try {
      const seeded = await api.seedDemos()
      setCampaigns(seeded.campaigns)
      const currentBrand = campaignDetail?.campaign.brand_name
      const match =
        seeded.campaigns.find((c) => c.brand_name === currentBrand) || seeded.campaigns[0]
      if (match) {
        setSelectedCampaignId(match.id)
        await syncInputsWithCampaign(match.id, seeded.campaigns, presets, true)
      }
      setInfoBanner(
        'All 3 demo campaigns (Starbucks, IKEA, CHAGEE) are now loaded with full delivery & A/B test data!',
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to repair demo campaigns')
    } finally {
      setPopulatingData(false)
    }
  }

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCampaignId) {
      setError('Please select a campaign first.')
      return
    }
    setRunning(true)
    setError(null)
    try {
      const numericBudget = Number(budgetUsd)
      const res = await api.runDecision(
        {
          campaign_id: selectedCampaignId,
          question: question.trim(),
          as_of: asOf,
          decision_deadline: decisionDeadline,
          budget_usd: numericBudget,
          objective,
          success_event: successEvent.trim(),
          outcome_value_usd: outcomeValueUsd ? Number(outcomeValueUsd) : null,
          incentive_cost_usd: incentiveCostUsd ? Number(incentiveCostUsd) : null,
          secondary_metric: secondaryMetric.trim(),
          secondary_operator: secondaryOperator,
          secondary_limit_pct: Number(secondaryLimitPct),
        },
        customGeminiKey,
      )
      setActiveRunId(res.decision_run.id)
      setResultBudget(numericBudget)
      setResultPlan(res.plan)
      setResultEval(res.eval_summary)
      setResultTrace(res.trace)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Decision run failed')
    } finally {
      setRunning(false)
    }
  }

  const selectedCamp = campaigns.find((c) => c.id === selectedCampaignId)
  const hasPreset = Boolean(selectedCamp && presets[selectedCamp.brand_name])
  const hasZeroDeliveries = Boolean(campaignDetail && campaignDetail.deliveries.length === 0)

  return (
    <div className="space-y-8">
      <div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 border border-indigo-500/30 px-3 py-1 text-xs font-semibold text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          AI Decision Studio
        </span>
        <h1 className="mt-2 text-2xl font-bold text-white">
          Run Evidence-Backed Budget & Creative Analysis
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Configure your decision cutoff date, financial objective, and quality guardrail. Python
          enforces every mathematical limit while Gemini synthesizes creative and A/B test strategy.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl bg-rose-500/10 border border-rose-500/30 p-4 text-xs text-rose-300">
          {error}
        </div>
      )}

      {infoBanner && (
        <div className="rounded-2xl bg-emerald-500/10 border border-emerald-500/30 p-4 text-xs text-emerald-300">
          {infoBanner}
        </div>
      )}

      {/* Configuration Form */}
      <form
        onSubmit={handleRun}
        className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-xs font-medium text-slate-300">Target Campaign</label>
              {hasPreset && selectedCamp && (
                <button
                  type="button"
                  onClick={() =>
                    void syncInputsWithCampaign(selectedCampaignId, campaigns, presets, true)
                  }
                  className="inline-flex items-center gap-1 text-[11px] text-indigo-400 hover:text-indigo-300 cursor-pointer"
                >
                  <Wand2 className="h-3 w-3" />
                  Load Recommended Scenario Preset
                </button>
              )}
            </div>
            <select
              required
              value={selectedCampaignId}
              onChange={(e) => void handleCampaignChange(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
            >
              <option value="" disabled>
                Select a campaign…
              </option>
              {campaigns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.brand_name} — {c.title} {c.is_demo ? '(Demo)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Available Budget (USD)
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              required
              value={budgetUsd}
              onChange={(e) => setBudgetUsd(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm font-semibold text-emerald-300 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Live Campaign Evidence Readiness Bar */}
        {campaignDetail && (
          <div
            className={`rounded-xl border p-4 text-xs ${
              hasZeroDeliveries
                ? 'bg-amber-500/10 border-amber-500/40 text-amber-200'
                : 'bg-slate-950/70 border-slate-800 text-slate-300'
            }`}
          >
            {hasZeroDeliveries ? (
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-bold text-amber-300">
                      "{campaignDetail.campaign.brand_name} — {campaignDetail.campaign.title}" currently has 0 historical ad deliveries!
                    </div>
                    <p className="mt-1 text-amber-200/90 leading-relaxed">
                      Until a campaign has historical spend and conversion reports, Python's financial guardrail protects your money by holding 100% of the budget in Unallocated Reserve ($0 allocated). Click the button on the right to populate realistic multi-channel ads, deliveries, refund guardrails, and an A/B test in 1 click!
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {campaignDetail.campaign.is_demo ? (
                    <button
                      type="button"
                      onClick={handleRepairDemos}
                      disabled={populatingData}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 hover:bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950 cursor-pointer disabled:opacity-50"
                    >
                      <Wrench className="h-3.5 w-3.5" />
                      {populatingData ? 'Loading Demos…' : 'Repair & Load All 3 Demo Campaigns'}
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={handlePopulateCustomStarter}
                        disabled={populatingData}
                        className="rounded-xl bg-amber-500 hover:bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950 cursor-pointer disabled:opacity-50"
                      >
                        {populatingData
                          ? 'Generating Data…'
                          : `⚡ Populate Sample Ads & Data for ${campaignDetail.campaign.brand_name}`}
                      </button>
                      <Link
                        to={`/campaigns/${campaignDetail.campaign.id}`}
                        className="rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-200"
                      >
                        Or Add Custom Data →
                      </Link>
                    </>
                  )}
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  <span>
                    <strong className="text-white">Evidence Ready:</strong>{' '}
                    {campaignDetail.scopes.length} Scopes • {campaignDetail.ads.length} Ads •{' '}
                    {campaignDetail.deliveries.length} Deliveries •{' '}
                    {campaignDetail.outcome_reports.length} Outcome/Funnel Reports •{' '}
                    {campaignDetail.secondary_reports.length} Guardrail Reports
                    {campaignDetail.ab_tests.length > 0
                      ? ` • Completed A/B Test Ready`
                      : ''}
                  </span>
                </div>
                <Link
                  to={`/campaigns/${campaignDetail.campaign.id}`}
                  className="text-indigo-400 hover:text-indigo-300 font-semibold"
                >
                  Edit Campaign Data & Media →
                </Link>
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Primary Objective
            </label>
            <select
              value={objective}
              onChange={(e) =>
                setObjective(
                  e.target.value as 'cost_per_outcome' | 'max_confirmed_outcomes' | 'net_value',
                )
              }
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            >
              <option value="cost_per_outcome">Minimize Cost Per Outcome (CPA)</option>
              <option value="max_confirmed_outcomes">Maximize Confirmed Outcomes</option>
              <option value="net_value">Maximize Net Profit Value</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Success Outcome Event
            </label>
            <input
              required
              value={successEvent}
              onChange={(e) => setSuccessEvent(e.target.value)}
              placeholder="e.g. purchase, demo_booked"
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              As-Of Date (No Future Leakage)
            </label>
            <input
              type="date"
              required
              value={asOf}
              onChange={(e) => setAsOf(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Decision Deadline
            </label>
            <input
              type="date"
              required
              value={decisionDeadline}
              onChange={(e) => setDecisionDeadline(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            />
          </div>
        </div>

        {objective === 'net_value' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 rounded-xl bg-slate-950/70 border border-indigo-500/20 p-4">
            <div>
              <label className="block text-xs font-medium text-indigo-300 mb-1">
                Gross Value per Outcome (USD)
              </label>
              <input
                type="number"
                step="0.01"
                value={outcomeValueUsd}
                onChange={(e) => setOutcomeValueUsd(e.target.value)}
                placeholder="e.g. 68.00"
                className="w-full rounded-lg bg-slate-900 border border-slate-800 px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-indigo-300 mb-1">
                Promo / Incentive Cost per Outcome (USD)
              </label>
              <input
                type="number"
                step="0.01"
                value={incentiveCostUsd}
                onChange={(e) => setIncentiveCostUsd(e.target.value)}
                placeholder="e.g. 10.00"
                className="w-full rounded-lg bg-slate-900 border border-slate-800 px-3 py-2 text-xs text-white"
              />
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Secondary Guardrail Metric
            </label>
            <input
              required
              value={secondaryMetric}
              onChange={(e) => setSecondaryMetric(e.target.value)}
              placeholder="e.g. refund_rate, bounce_rate"
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Operator</label>
            <select
              value={secondaryOperator}
              onChange={(e) => setSecondaryOperator(e.target.value as '<=' | '>=' | '<' | '>')}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            >
              <option value="<=">&lt;= (At Most)</option>
              <option value="<">&lt; (Strictly Below)</option>
              <option value=">=">&gt;= (At Least)</option>
              <option value=">">&gt; (Strictly Above)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Threshold Limit (%)
            </label>
            <input
              type="number"
              step="0.01"
              required
              value={secondaryLimitPct}
              onChange={(e) => setSecondaryLimitPct(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-white"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Strategic Question / Prompt for AI Marketing Copilot
          </label>
          <textarea
            rows={3}
            required
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="w-full rounded-xl bg-slate-950 border border-slate-800 p-3.5 text-xs text-white focus:border-indigo-500 focus:outline-none"
          />
        </div>

        {/* Optional BYOK Gemini Key */}
        <div className="pt-1">
          <button
            type="button"
            onClick={() => setShowByok(!showByok)}
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-indigo-300 cursor-pointer"
          >
            <KeyRound className="h-3.5 w-3.5" />
            {showByok
              ? 'Hide Custom Gemini API Key'
              : 'Optional: Use Your Own Gemini API Key (BYOK)'}
          </button>

          {showByok && (
            <div className="mt-2.5 max-w-lg">
              <input
                type="password"
                value={customGeminiKey}
                onChange={(e) => setCustomGeminiKey(e.target.value)}
                placeholder="Paste personal GEMINI_API_KEY (never stored in database)"
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2 text-xs text-white"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                Leave blank to use the server default key. Sent only in memory via request header.
              </p>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end pt-2">
          <button
            type="submit"
            disabled={running || !selectedCampaignId}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-6 py-3 text-sm font-bold text-white shadow-lg shadow-indigo-600/25 transition cursor-pointer disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {running
              ? 'Running Python Financial Engine + Gemini Strategist…'
              : 'Run AI Marketing Copilot'}
          </button>
        </div>
      </form>

      {/* Results View */}
      {resultPlan && resultEval && (
        <DecisionResultPanel
          runId={activeRunId}
          totalBudgetUsd={resultBudget}
          plan={resultPlan}
          evalSummary={resultEval}
          trace={resultTrace}
        />
      )}
    </div>
  )
}
