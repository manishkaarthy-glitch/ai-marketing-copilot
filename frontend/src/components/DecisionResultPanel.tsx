import React, { useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
  CartesianGrid,
} from 'recharts'
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Download,
  ShieldCheck,
  Sparkles,
  FlaskConical,
  FileSearch,
  Cpu,
  ChevronDown,
  ChevronUp,
} from 'lucide-react'
import {
  api,
  CampaignPlanOutput,
  EvalSummary,
  AgentTrace,
} from '../lib/api'

interface Props {
  runId?: string
  totalBudgetUsd: number
  plan: CampaignPlanOutput
  evalSummary: EvalSummary
  trace?: AgentTrace
}

const BAR_COLORS = ['#6366f1', '#10b981', '#06b6d4', '#f59e0b', '#ec4899', '#8b5cf6']

export const DecisionResultPanel: React.FC<Props> = ({
  runId,
  totalBudgetUsd,
  plan,
  evalSummary,
  trace,
}) => {
  const [downloading, setDownloading] = useState(false)
  const [showTrace, setShowTrace] = useState(false)

  const allocatedTotal = plan.allocations_json.reduce(
    (acc, item) => acc + Number(item.allocation_usd || 0),
    0,
  )

  const chartData = [
    ...plan.allocations_json.map((a) => ({
      name: `${a.ad_variant_id} (${a.scope.scope_id})`,
      usd: Number(a.allocation_usd.toFixed(2)),
      isUnallocated: false,
    })),
    {
      name: 'Unallocated Reserve',
      usd: Number(plan.unallocated_budget_usd.toFixed(2)),
      isUnallocated: true,
    },
  ]

  const verdictStyle =
    evalSummary.verdict === 'PASS'
      ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300'
      : evalSummary.verdict === 'WARN'
        ? 'bg-amber-500/10 border-amber-500/40 text-amber-300'
        : 'bg-rose-500/10 border-rose-500/40 text-rose-300'

  const VerdictIcon =
    evalSummary.verdict === 'PASS'
      ? CheckCircle2
      : evalSummary.verdict === 'WARN'
        ? AlertTriangle
        : XCircle

  const handleExport = async () => {
    if (!runId) return
    setDownloading(true)
    try {
      await api.downloadDecisionCsv(runId, `decision_${plan.case_id}.csv`)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Export failed')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Audit & Guardrail Header */}
      <div className={`rounded-2xl border p-5 ${verdictStyle}`}>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <VerdictIcon className="h-6 w-6 shrink-0 mt-0.5" />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-bold uppercase tracking-wider">
                  Self-Evaluator Audit: {evalSummary.verdict}
                </span>
                <span className="rounded-full bg-slate-900/70 px-2.5 py-0.5 text-xs text-slate-300 border border-slate-700">
                  Case ID: {plan.case_id}
                </span>
                {trace?.token_usage && (
                  <span className="rounded-full bg-slate-900/70 px-2.5 py-0.5 text-xs text-indigo-300 border border-indigo-500/30">
                    {trace.token_usage.model} • {trace.token_usage.total_tokens.toLocaleString()} tokens
                  </span>
                )}
              </div>
              <ul className="mt-1.5 space-y-0.5 text-xs opacity-90">
                {evalSummary.notes.map((note, idx) => (
                  <li key={idx}>• {note}</li>
                ))}
              </ul>
            </div>
          </div>

          {runId && (
            <button
              onClick={handleExport}
              disabled={downloading}
              className="inline-flex items-center gap-2 rounded-xl bg-slate-900/90 hover:bg-slate-800 border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-100 transition cursor-pointer disabled:opacity-50"
            >
              <Download className="h-4 w-4 text-indigo-400" />
              {downloading ? 'Exporting…' : 'Export Official CSV'}
            </button>
          )}
        </div>

        <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
          <div className="rounded-lg bg-slate-950/60 px-3 py-2 flex items-center justify-between border border-slate-800">
            <span className="text-slate-400">Temporal & Citation Check</span>
            <span className={evalSummary.evidence_ok ? 'text-emerald-400 font-semibold' : 'text-rose-400 font-semibold'}>
              {evalSummary.evidence_ok ? 'Verified' : 'Issue'}
            </span>
          </div>
          <div className="rounded-lg bg-slate-950/60 px-3 py-2 flex items-center justify-between border border-slate-800">
            <span className="text-slate-400">KPI & Secondary Constraint Math</span>
            <span className={evalSummary.reasoning_ok ? 'text-emerald-400 font-semibold' : 'text-rose-400 font-semibold'}>
              {evalSummary.reasoning_ok ? 'Deterministic Python' : 'Mismatch'}
            </span>
          </div>
          <div className="rounded-lg bg-slate-950/60 px-3 py-2 flex items-center justify-between border border-slate-800">
            <span className="text-slate-400">Budget & Spend Cap Guardrail</span>
            <span className={evalSummary.decision_ok ? 'text-emerald-400 font-semibold' : 'text-rose-400 font-semibold'}>
              {evalSummary.decision_ok ? '100% Enforced' : 'Violation'}
            </span>
          </div>
        </div>
      </div>

      {/* Financial Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
          <div className="text-xs text-slate-400">Requested Total Budget</div>
          <div className="mt-1 text-2xl font-bold text-white">
            ${totalBudgetUsd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        </div>
        <div className="rounded-2xl bg-slate-900 border border-indigo-500/30 p-4">
          <div className="text-xs text-indigo-300">Allocated to Qualified Ads</div>
          <div className="mt-1 text-2xl font-bold text-indigo-400">
            ${allocatedTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="mt-0.5 text-xs text-slate-400">
            Across {plan.allocations_json.length} ad/scope placement(s)
          </div>
        </div>
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
          <div className="text-xs text-slate-400">Unallocated Safe Reserve</div>
          <div className="mt-1 text-2xl font-bold text-emerald-400">
            ${plan.unallocated_budget_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="mt-0.5 text-xs text-slate-500">
            Held back from capped or unproven ads
          </div>
        </div>
      </div>

      {/* Budget Chart + Rationale */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
          <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-indigo-400" />
            Budget Allocation Breakdown (USD)
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: 4, bottom: 24 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="name"
                  tick={{ fill: '#94a3b8', fontSize: 11 }}
                  angle={-15}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    color: '#f8fafc',
                  }}
                  formatter={(value: number) => [`$${value.toFixed(2)}`, 'Amount']}
                />
                <Bar dataKey="usd" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.isUnallocated ? '#475569' : BAR_COLORS[index % BAR_COLORS.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5 flex flex-col">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            Executive Strategy Rationale
          </h3>
          <p className="text-sm text-slate-300 leading-relaxed whitespace-pre-line flex-1">
            {plan.rationale}
          </p>
          {plan.allocations_json.length > 0 && (
            <div className="mt-4 pt-3 border-t border-slate-800">
              <div className="text-xs font-medium text-slate-400 mb-2">Exact Approved Allocations</div>
              <div className="flex flex-wrap gap-2">
                {plan.allocations_json.map((a, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500/15 border border-indigo-500/30 px-3 py-1 text-xs font-medium text-indigo-200"
                  >
                    <span>{a.ad_variant_id}</span>
                    <span className="text-slate-400">@</span>
                    <span>{a.scope.scope_id}</span>
                    <span className="font-bold text-white ml-1">${a.allocation_usd.toFixed(2)}</span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Candidate Decision Metrics Table */}
      <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
        <h3 className="text-sm font-semibold text-white mb-3">
          Candidate Ad × Scope Performance & Constraint Matrix
        </h3>
        {plan.decision_metrics_json.length === 0 ? (
          <p className="text-xs text-slate-400">No candidate placements recorded for this run.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4">Ad Variant</th>
                  <th className="py-2.5 pr-4">Scope</th>
                  <th className="py-2.5 pr-4">Primary Status</th>
                  <th className="py-2.5 pr-4">Primary KPI</th>
                  <th className="py-2.5 pr-4">Confirmed Outcomes</th>
                  <th className="py-2.5 pr-4">Hist. Spend</th>
                  <th className="py-2.5 pr-4">Secondary Metric</th>
                  <th className="py-2.5">Guardrail Check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {plan.decision_metrics_json.map((dm, idx) => {
                  const meets = dm.secondary.meets_limit
                  return (
                    <tr key={idx} className="hover:bg-slate-800/40">
                      <td className="py-2.5 pr-4 font-semibold text-white">{dm.ad_variant_id}</td>
                      <td className="py-2.5 pr-4 text-slate-300">{dm.scope.scope_id}</td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            dm.primary.status === 'confirmed'
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : dm.primary.status === 'pending'
                                ? 'bg-amber-500/15 text-amber-300'
                                : 'bg-slate-800 text-slate-400'
                          }`}
                        >
                          {dm.primary.status}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-slate-200">
                        <div className="text-[10px] text-slate-500">{dm.primary.name}</div>
                        {dm.primary.value !== null
                          ? `${dm.primary.unit.toLowerCase().includes('usd') ? '$' : ''}${dm.primary.value.toFixed(2)}`
                          : '—'}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-300">
                        {dm.qualifying_outcomes ?? '—'}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-300">
                        {dm.spend_usd !== null && dm.spend_usd !== undefined
                          ? `$${dm.spend_usd.toFixed(2)}`
                          : '—'}
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-slate-300">
                        {dm.secondary.name}:{' '}
                        {dm.secondary.value !== null ? `${dm.secondary.value.toFixed(2)}%` : dm.secondary.status}{' '}
                        <span className="text-slate-500">
                          ({dm.secondary.operator} {dm.secondary.limit}%)
                        </span>
                      </td>
                      <td className="py-2.5">
                        {meets === true ? (
                          <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                            PASS
                          </span>
                        ) : meets === false ? (
                          <span className="rounded-full bg-rose-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-rose-300">
                            BLOCKED
                          </span>
                        ) : (
                          <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-300">
                            UNSETTLED
                          </span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Creative Recommendations & A/B Tests */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-pink-400" />
            Creative & Copy Recommendations ({plan.creative_recommendations_json.length})
          </h3>
          {plan.creative_recommendations_json.length === 0 ? (
            <p className="text-xs text-slate-400">
              No creative modifications recommended for this decision window.
            </p>
          ) : (
            <div className="space-y-3">
              {plan.creative_recommendations_json.map((rec, i) => (
                <div key={i} className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-semibold text-pink-300">
                      {rec.ad_variant_id || 'Campaign Creative'} • {rec.element}
                    </span>
                    {rec.source_id && (
                      <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-400">
                        ref: {rec.source_id}
                      </span>
                    )}
                  </div>
                  <div className="text-slate-200 font-medium">{rec.proposed_change}</div>
                  {rec.reason && <div className="mt-1 text-slate-400">{rec.reason}</div>}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-cyan-400" />
            A/B Experiments & Controlled Comparisons ({plan.comparisons_json.length})
          </h3>
          {plan.comparisons_json.length === 0 ? (
            <p className="text-xs text-slate-400">
              No controlled A/B comparisons analyzed or proposed for this run.
            </p>
          ) : (
            <div className="space-y-3">
              {plan.comparisons_json.map((cmp, i) => (
                <div key={i} className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                    <span className="font-semibold text-cyan-300 uppercase">
                      {cmp.status} {cmp.comparison_id ? `• ${cmp.comparison_id}` : ''}
                    </span>
                    <span className="text-slate-400">
                      Arms: <strong className="text-slate-200">{cmp.arms.join(' vs. ')}</strong>
                    </span>
                  </div>
                  <div className="text-slate-400 mb-1">
                    Varied: <span className="text-slate-200">{cmp.varied.join(', ') || '—'}</span> • Held Fixed:{' '}
                    <span className="text-slate-200">{cmp.held_fixed.join(', ') || '—'}</span>
                  </div>
                  {cmp.finding && <div className="text-slate-200 mt-1">Finding: {cmp.finding}</div>}
                  {cmp.decision_rule && (
                    <div className="text-slate-200 mt-1">Decision Rule: {cmp.decision_rule}</div>
                  )}
                  {cmp.estimated_cost_usd !== null && cmp.estimated_cost_usd !== undefined && (
                    <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                        Est. Cost: ${cmp.estimated_cost_usd.toFixed(2)} (not deducted from reserve)
                      </span>
                      {cmp.fits_budget !== null && cmp.fits_budget !== undefined && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                          Fits Budget: {cmp.fits_budget ? 'Yes' : 'No'}
                        </span>
                      )}
                      {cmp.fits_deadline !== null && cmp.fits_deadline !== undefined && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                          Fits Deadline: {cmp.fits_deadline ? 'Yes' : 'No'}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Evidence References & Agent Trace Drawer */}
      <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <FileSearch className="h-4 w-4 text-emerald-400" />
            Auditable Evidence Citations ({plan.evidence_refs_json.length})
          </h3>
          {trace && (
            <button
              onClick={() => setShowTrace(!showTrace)}
              className="inline-flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 cursor-pointer"
            >
              <Cpu className="h-3.5 w-3.5" />
              {showTrace ? 'Hide Agent Execution Trace' : 'Show Agent Execution Trace'}
              {showTrace ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {plan.evidence_refs_json.map((ref, idx) => (
            <div
              key={idx}
              className="rounded-lg bg-slate-950/60 border border-slate-800/80 px-3 py-2 text-xs flex items-start gap-2"
            >
              <span className="rounded bg-emerald-500/15 border border-emerald-500/30 px-1.5 py-0.5 font-mono text-[11px] text-emerald-300 shrink-0">
                {ref.source_id}
              </span>
              <span className="text-slate-300">{ref.detail}</span>
            </div>
          ))}
        </div>

        {showTrace && trace && (
          <div className="mt-4 pt-4 border-t border-slate-800 space-y-2 text-xs">
            <div className="font-semibold text-slate-300">
              Engine Status: <span className="text-indigo-300">{trace.status}</span> • Tool Calls:{' '}
              {trace.tool_calls.length}
            </div>
            {trace.tool_calls.length > 0 && (
              <div className="space-y-1.5">
                {trace.tool_calls.map((tc, i) => (
                  <div key={i} className="rounded bg-slate-950 p-2.5 border border-slate-800 font-mono text-[11px]">
                    <div className="text-indigo-300">
                      #{tc.iteration} {tc.tool_name}({JSON.stringify(tc.arguments)})
                    </div>
                    <div className="text-slate-400 mt-1 truncate">{tc.result_summary}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
