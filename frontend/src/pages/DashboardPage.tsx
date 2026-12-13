import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Sparkles,
  Plus,
  Rocket,
  FolderKanban,
  Trash2,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
} from 'lucide-react'
import { api, Campaign, DecisionRunRecord } from '../lib/api'

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate()
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [decisions, setDecisions] = useState<DecisionRunRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [seeding, setSeeding] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [showCreateModal, setShowCreateModal] = useState(false)
  const [brandName, setBrandName] = useState('')
  const [title, setTitle] = useState('')
  const [briefMarkdown, setBriefMarkdown] = useState('')
  const [seedStarterData, setSeedStarterData] = useState(true)
  const [creating, setCreating] = useState(false)

  const loadAll = async () => {
    setLoading(true)
    setError(null)
    try {
      const [cRes, dRes] = await Promise.all([api.listCampaigns(), api.listDecisions()])
      setCampaigns(cRes.campaigns)
      setDecisions(dRes.decisions)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workspace')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAll()
  }, [])

  const handleSeedDemos = async () => {
    setSeeding(true)
    setError(null)
    try {
      await api.seedDemos()
      await loadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load demo campaigns')
    } finally {
      setSeeding(false)
    }
  }

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreating(true)
    setError(null)
    try {
      const res = await api.createCampaign({
        brand_name: brandName.trim(),
        title: title.trim(),
        brief_markdown: briefMarkdown,
        seed_starter_data: seedStarterData,
      })
      setShowCreateModal(false)
      setBrandName('')
      setTitle('')
      setBriefMarkdown('')
      if (seedStarterData) {
        navigate(`/studio?campaign=${res.campaign.id}`)
      } else {
        navigate(`/campaigns/${res.campaign.id}`)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create campaign')
    } finally {
      setCreating(false)
    }
  }

  const handleDelete = async (id: string, name: string) => {
    if (!window.confirm(`Delete campaign "${name}" and all its records?`)) return
    try {
      await api.deleteCampaign(id)
      await loadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    }
  }

  return (
    <div className="space-y-8">
      {/* Hero Action Banner */}
      <div className="rounded-3xl bg-gradient-to-r from-indigo-950/90 via-slate-900 to-slate-900 border border-indigo-500/30 p-6 lg:p-8 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 border border-indigo-500/30 px-3 py-1 text-xs font-semibold text-indigo-300">
            <Sparkles className="h-3.5 w-3.5" />
            AI Marketing Strategist Workspace
          </span>
          <h1 className="mt-3 text-2xl lg:text-3xl font-bold text-white">
            Campaign Intelligence & Budget Guardrails
          </h1>
          <p className="mt-1.5 text-sm text-slate-300 max-w-2xl">
            Load our 3 pre-built multi-channel brand scenarios in one click to test AI budget
            allocation immediately, or build your own custom campaign from forms, CSVs, and ad
            creatives.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <button
            onClick={handleSeedDemos}
            disabled={seeding}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 px-4 py-2.5 text-xs sm:text-sm font-semibold text-white shadow-lg shadow-emerald-600/20 transition cursor-pointer disabled:opacity-50"
          >
            <Rocket className="h-4 w-4" />
            {seeding ? 'Seeding 3 Demo Brands…' : 'Load 3 Demo Campaigns (1-Click)'}
          </button>

          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2.5 text-xs sm:text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            New Custom Campaign
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl bg-rose-500/10 border border-rose-500/30 p-4 text-xs text-rose-300">
          {error}
        </div>
      )}

      {/* Campaigns Grid */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <FolderKanban className="h-5 w-5 text-indigo-400" />
            Your Campaigns ({campaigns.length})
          </h2>
        </div>

        {loading ? (
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-10 text-center text-sm text-slate-400">
            Loading your workspace…
          </div>
        ) : campaigns.length === 0 ? (
          <div className="rounded-2xl bg-slate-900 border border-dashed border-slate-700 p-12 text-center">
            <h3 className="text-base font-semibold text-white">No campaigns in your workspace yet</h3>
            <p className="mt-1 text-xs text-slate-400 max-w-md mx-auto">
              Click <strong>"Load 3 Demo Campaigns (1-Click)"</strong> above to populate the Starbucks,
              IKEA, and CHAGEE sample scenarios, or create a blank custom campaign.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {campaigns.map((camp) => (
              <div
                key={camp.id}
                className="rounded-2xl bg-slate-900 border border-slate-800 hover:border-indigo-500/40 transition p-5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
                      {camp.brand_name}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {camp.is_demo && (
                        <span className="rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                          DEMO
                        </span>
                      )}
                      <button
                        onClick={() => handleDelete(camp.id, camp.title)}
                        title="Delete campaign"
                        className="text-slate-500 hover:text-rose-400 p-1 cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <h3 className="mt-1 text-base font-bold text-white">{camp.title}</h3>
                  <p className="mt-2 text-xs text-slate-400 line-clamp-3">
                    {camp.brief_markdown
                      ? camp.brief_markdown.replace(/[#*`]/g, '').slice(0, 150)
                      : 'No brief added yet. Open Data & Media to configure scopes, ads, and deliveries.'}
                  </p>
                </div>

                <div className="mt-5 pt-4 border-t border-slate-800 flex items-center justify-between gap-2">
                  <Link
                    to={`/campaigns/${camp.id}`}
                    className="rounded-xl bg-slate-800 hover:bg-slate-700 px-3 py-2 text-xs font-medium text-slate-200 transition"
                  >
                    Data & Media
                  </Link>
                  <Link
                    to={`/studio?campaign=${camp.id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white transition"
                  >
                    Run AI Decision
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Recent AI Decision Runs */}
      <div>
        <h2 className="text-lg font-bold text-white mb-4 flex items-center gap-2">
          <Clock className="h-5 w-5 text-emerald-400" />
          Recent AI Decision Runs ({decisions.length})
        </h2>

        {decisions.length === 0 ? (
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 text-xs text-slate-400">
            No decisions executed yet. Select any campaign and click <strong>Run AI Decision</strong>{' '}
            to generate your first verified budget plan.
          </div>
        ) : (
          <div className="rounded-2xl bg-slate-900 border border-slate-800 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-950/60 text-slate-400">
                    <th className="py-3 px-4">Case ID</th>
                    <th className="py-3 px-4">Objective</th>
                    <th className="py-3 px-4">Budget</th>
                    <th className="py-3 px-4">Unallocated</th>
                    <th className="py-3 px-4">Audit Verdict</th>
                    <th className="py-3 px-4">As-Of Cutoff</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {decisions.slice(0, 10).map((run) => {
                    const verdict = run.eval_summary?.verdict || 'PASS'
                    return (
                      <tr key={run.id} className="hover:bg-slate-800/40">
                        <td className="py-3 px-4 font-mono text-indigo-300">
                          {run.plan_output?.case_id || run.id.slice(0, 8)}
                        </td>
                        <td className="py-3 px-4 text-slate-200">
                          {run.request_payload?.objective} ({run.request_payload?.success_event})
                        </td>
                        <td className="py-3 px-4 font-semibold text-white">
                          ${Number(run.request_payload?.budget_usd || 0).toFixed(2)}
                        </td>
                        <td className="py-3 px-4 text-slate-300">
                          ${Number(run.plan_output?.unallocated_budget_usd || 0).toFixed(2)}
                        </td>
                        <td className="py-3 px-4">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              verdict === 'PASS'
                                ? 'bg-emerald-500/15 text-emerald-300'
                                : verdict === 'WARN'
                                  ? 'bg-amber-500/15 text-amber-300'
                                  : 'bg-rose-500/15 text-rose-300'
                            }`}
                          >
                            {verdict === 'PASS' ? (
                              <CheckCircle2 className="h-3 w-3" />
                            ) : verdict === 'WARN' ? (
                              <AlertTriangle className="h-3 w-3" />
                            ) : (
                              <XCircle className="h-3 w-3" />
                            )}
                            {verdict}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-slate-400">{run.request_payload?.as_of}</td>
                        <td className="py-3 px-4 text-right">
                          <Link
                            to={`/studio?run=${run.id}`}
                            className="text-indigo-400 hover:text-indigo-300 font-semibold"
                          >
                            View Report →
                          </Link>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Create Custom Campaign Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-700 p-6 shadow-2xl">
            <h3 className="text-lg font-bold text-white">Create Custom Campaign</h3>
            <p className="text-xs text-slate-400 mt-1">
              Set up your brand container first, then add scopes, ads, deliveries, or CSV files.
            </p>

            <form onSubmit={handleCreateCampaign} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Brand Name</label>
                <input
                  required
                  value={brandName}
                  onChange={(e) => setBrandName(e.target.value)}
                  placeholder="e.g. NovaFit Apparel"
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Campaign Title
                </label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Q3 Summer Acquisition Push"
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Campaign Brief & Strategy Notes (Markdown)
                </label>
                <textarea
                  rows={3}
                  value={briefMarkdown}
                  onChange={(e) => setBriefMarkdown(e.target.value)}
                  placeholder="# Campaign Brief&#10;Describe target audience, value per conversion, or special rules..."
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <label className="flex items-start gap-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 p-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={seedStarterData}
                  onChange={(e) => setSeedStarterData(e.target.checked)}
                  className="mt-0.5 rounded border-slate-700"
                />
                <span className="text-xs text-slate-200 leading-relaxed">
                  <strong className="text-indigo-300">Auto-populate realistic starter ads, deliveries & A/B test data</strong>
                  <br />
                  <span className="text-slate-400">
                    Recommended so you can test budget allocation immediately (uncheck if you prefer to upload your own CSVs from scratch).
                  </span>
                </span>
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-xl bg-slate-800 hover:bg-slate-700 px-4 py-2 text-xs font-semibold text-slate-300 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
                >
                  {creating ? 'Creating…' : 'Create & Configure →'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
