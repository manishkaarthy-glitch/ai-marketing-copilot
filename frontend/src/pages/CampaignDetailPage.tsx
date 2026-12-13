import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  Upload,
  FileSpreadsheet,
  Download,
  Image as ImageIcon,
  Save,
  Plus,
} from 'lucide-react'
import { api, CampaignDetailResponse } from '../lib/api'

type TabKey = 'brief' | 'scopes' | 'ads' | 'deliveries' | 'csv'

const CSV_KINDS = [
  { key: 'scopes', label: 'Scopes (Placements & Spend Caps)' },
  { key: 'ads', label: 'Ads (Copy, CTA, Source)' },
  { key: 'deliveries', label: 'Daily Deliveries (Impressions, Clicks, Spend)' },
  { key: 'outcome_reports', label: 'Outcome & Funnel Reports (Conversions & Settlement Dates)' },
  { key: 'secondary_reports', label: 'Secondary Guardrail Reports (Refund, Bounce, Early Cancel)' },
  { key: 'ad_limits', label: 'Time-Varying Ad Spend & Capacity Limits' },
]

export const CampaignDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [data, setData] = useState<CampaignDetailResponse | null>(null)
  const [activeTab, setActiveTab] = useState<TabKey>('brief')
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const [briefDraft, setBriefDraft] = useState('')
  const [savingBrief, setSavingBrief] = useState(false)

  // Scope form
  const [scopeCode, setScopeCode] = useState('sc_1')
  const [audience, setAudience] = useState('Core Buyers 25-44')
  const [platform, setPlatform] = useState('Instagram')
  const [channel, setChannel] = useState('instagram_feed')
  const [maxSpend, setMaxSpend] = useState('400')

  // Ad form
  const [adCode, setAdCode] = useState('ad_1')
  const [adCopy, setAdCopy] = useState('')
  const [adCta, setAdCta] = useState('Shop Now')
  const [uploadingAdCode, setUploadingAdCode] = useState<string | null>(null)

  // Delivery + Outcome quick forms
  const [delivCode, setDelivCode] = useState('del_1')
  const [delivScope, setDelivScope] = useState('sc_1')
  const [delivAd, setDelivAd] = useState('ad_1')
  const [delivDate, setDelivDate] = useState('2026-04-05')
  const [impressions, setImpressions] = useState('10000')
  const [clicks, setClicks] = useState('320')
  const [spendUsd, setSpendUsd] = useState('120')

  const [repCode, setRepCode] = useState('out_1')
  const [repDeliv, setRepDeliv] = useState('del_1')
  const [repEvent, setRepEvent] = useState('purchase')
  const [repCount, setRepCount] = useState('12')
  const [repReportedOn, setRepReportedOn] = useState('2026-04-08')
  const [repSettlesOn, setRepSettlesOn] = useState('2026-04-08')

  const [secCode, setSecCode] = useState('sec_1')
  const [secDeliv, setSecDeliv] = useState('del_1')
  const [secMetric, setSecMetric] = useState('refund_rate')
  const [secNum, setSecNum] = useState('1')
  const [secDen, setSecDen] = useState('25')
  const [secReportedOn, setSecReportedOn] = useState('2026-04-08')

  // CSV upload state
  const [csvKind, setCsvKind] = useState('scopes')
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [importingCsv, setImportingCsv] = useState(false)
  const [generatingStarter, setGeneratingStarter] = useState(false)

  const refresh = async () => {
    if (!id) return
    setLoading(true)
    try {
      const detail = await api.getCampaignDetail(id)
      setData(detail)
      setBriefDraft(detail.campaign.brief_markdown || '')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load campaign')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void refresh()
  }, [id])

  const notify = (msg: string) => {
    setMessage(msg)
    setError(null)
  }

  const handleSaveBrief = async () => {
    if (!id) return
    setSavingBrief(true)
    try {
      await api.updateCampaign(id, { brief_markdown: briefDraft })
      notify('Campaign brief saved.')
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save brief')
    } finally {
      setSavingBrief(false)
    }
  }

  const handleAddScope = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await api.addRecord(id, 'scopes', {
        scope_code: scopeCode.trim(),
        country: 'US',
        audience: audience.trim(),
        platform: platform.trim(),
        channel: channel.trim(),
        eligible: 1,
        max_spend_usd: maxSpend ? Number(maxSpend) : null,
      })
      notify(`Saved scope ${scopeCode}.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add scope')
    }
  }

  const handleAddAd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !data) return
    try {
      await api.addRecord(id, 'ads', {
        ad_code: adCode.trim(),
        brand: data.campaign.brand_name,
        ad_source: 'campaign',
        ad_copy: adCopy.trim() || null,
        cta: adCta.trim() || null,
      })
      notify(`Saved ad ${adCode}.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add ad')
    }
  }

  const handleCreativeUpload = async (targetAdCode: string, file: File | null) => {
    if (!id || !file) return
    setUploadingAdCode(targetAdCode)
    try {
      await api.uploadAdCreative(id, targetAdCode, file)
      notify(`Uploaded creative "${file.name}" to ${targetAdCode} in private Supabase Storage.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Media upload failed')
    } finally {
      setUploadingAdCode(null)
    }
  }

  const handleAddDelivery = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await api.addRecord(id, 'deliveries', {
        delivery_code: delivCode.trim(),
        scope_code: delivScope.trim(),
        ad_code: delivAd.trim(),
        delivery_date: delivDate,
        impressions: Number(impressions),
        clicks: Number(clicks),
        spend_usd: Number(spendUsd),
      })
      notify(`Saved delivery ${delivCode}.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add delivery')
    }
  }

  const handleAddOutcome = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await api.addRecord(id, 'outcomes', {
        report_code: repCode.trim(),
        delivery_code: repDeliv.trim(),
        event: repEvent.trim(),
        stage: 'outcome',
        count: Number(repCount),
        reported_on: repReportedOn,
        settles_on: repSettlesOn || repReportedOn,
      })
      notify(`Saved outcome report ${repCode}.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add outcome report')
    }
  }

  const handleAddSecondary = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await api.addRecord(id, 'secondary', {
        report_code: secCode.trim(),
        delivery_code: secDeliv.trim(),
        metric: secMetric.trim(),
        numerator: Number(secNum),
        denominator: Number(secDen),
        window_days: 7,
        reported_on: secReportedOn,
        settles_on: secReportedOn,
      })
      notify(`Saved secondary report ${secCode}.`)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add secondary report')
    }
  }

  const handleCsvImport = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !csvFile) return
    setImportingCsv(true)
    try {
      const res = await api.importCsv(id, csvKind, csvFile)
      notify(`Imported ${res.imported_count} row(s) into ${res.table}.`)
      setCsvFile(null)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CSV import failed')
    } finally {
      setImportingCsv(false)
    }
  }

  const handleGenerateStarter = async () => {
    if (!id) return
    setGeneratingStarter(true)
    try {
      await api.generateStarterData(id)
      notify('Populated starter scopes, ads, deliveries, refund guardrails, and A/B test data!')
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to populate starter data')
    } finally {
      setGeneratingStarter(false)
    }
  }

  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-400">Loading campaign data…</div>
  }

  if (!data) {
    return <div className="p-10 text-center text-sm text-rose-400">Campaign not found.</div>
  }

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Workspace
          </Link>
          <div className="flex items-center gap-2.5">
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-400">
              {data.campaign.brand_name}
            </span>
            {data.campaign.is_demo && (
              <span className="rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                DEMO DATA
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-white">{data.campaign.title}</h1>
        </div>

        <Link
          to={`/studio?campaign=${data.campaign.id}`}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition"
        >
          Open in AI Decision Studio
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      {/* Empty Campaign Quick-Populate Callout */}
      {data.deliveries.length === 0 && (
        <div className="rounded-2xl bg-amber-500/10 border border-amber-500/30 p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs text-amber-200 max-w-2xl">
            <strong className="text-amber-300">This campaign has 0 historical ad deliveries yet.</strong>{' '}
            Add scopes, ads, and deliveries below (or via Bulk CSV), or click the button on the right to
            auto-generate realistic multi-channel sample ads, deliveries, guardrails, and an A/B test for{' '}
            <strong>{data.campaign.brand_name}</strong>.
          </div>
          <button
            type="button"
            onClick={handleGenerateStarter}
            disabled={generatingStarter}
            className="rounded-xl bg-amber-500 hover:bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950 transition cursor-pointer disabled:opacity-50"
          >
            {generatingStarter
              ? 'Generating Sample Data…'
              : `⚡ Populate Sample Data for ${data.campaign.brand_name}`}
          </button>
        </div>
      )}

      {/* Record Counters */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {[
          { label: 'Scopes', count: data.scopes.length },
          { label: 'Ads', count: data.ads.length },
          { label: 'Deliveries', count: data.deliveries.length },
          { label: 'Outcome Reports', count: data.outcome_reports.length },
          { label: 'Secondary Reports', count: data.secondary_reports.length },
        ].map((stat) => (
          <div
            key={stat.label}
            className="rounded-xl bg-slate-900 border border-slate-800 px-4 py-3"
          >
            <div className="text-[11px] text-slate-400">{stat.label}</div>
            <div className="text-xl font-bold text-white mt-0.5">{stat.count}</div>
          </div>
        ))}
      </div>

      {message && (
        <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/30 px-4 py-2.5 text-xs text-emerald-300">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-2.5 text-xs text-rose-300">
          {error}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
        {(
          [
            ['brief', '1. Campaign Brief'],
            ['scopes', `2. Scopes (${data.scopes.length})`],
            ['ads', `3. Ads & Creatives (${data.ads.length})`],
            ['deliveries', `4. Deliveries & Reports (${data.deliveries.length})`],
            ['csv', '5. Bulk CSV Import / Templates'],
          ] as Array<[TabKey, string]>
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition cursor-pointer ${
              activeTab === key
                ? 'bg-indigo-600 text-white'
                : 'bg-slate-900 text-slate-400 hover:text-white border border-slate-800'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Tab 1: Brief */}
      {activeTab === 'brief' && (
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white">Campaign Brief (Markdown)</h3>
              <p className="text-xs text-slate-400">
                Gemini reads this brief alongside your numeric performance tables when reasoning
                about creative direction and strategic trade-offs.
              </p>
            </div>
            <button
              onClick={handleSaveBrief}
              disabled={savingBrief}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {savingBrief ? 'Saving…' : 'Save Brief'}
            </button>
          </div>
          <textarea
            rows={10}
            value={briefDraft}
            onChange={(e) => setBriefDraft(e.target.value)}
            className="w-full rounded-xl bg-slate-950 border border-slate-800 p-4 font-mono text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          />
        </div>
      )}

      {/* Tab 2: Scopes */}
      {activeTab === 'scopes' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form
            onSubmit={handleAddScope}
            className="rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-3"
          >
            <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
              <Plus className="h-4 w-4 text-indigo-400" />
              Add or Update Scope
            </h3>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Scope ID</label>
              <input
                required
                value={scopeCode}
                onChange={(e) => setScopeCode(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Audience Segment</label>
              <input
                required
                value={audience}
                onChange={(e) => setAudience(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Platform</label>
                <input
                  required
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Channel</label>
                <input
                  required
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Max Spend Cap (USD, optional)
              </label>
              <input
                type="number"
                step="0.01"
                value={maxSpend}
                onChange={(e) => setMaxSpend(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 hover:bg-indigo-500 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              Save Scope
            </button>
          </form>

          <div className="lg:col-span-2 rounded-2xl bg-slate-900 border border-slate-800 p-5 overflow-x-auto">
            <h3 className="text-sm font-bold text-white mb-3">Configured Scopes</h3>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3">Scope ID</th>
                  <th className="py-2 pr-3">Audience</th>
                  <th className="py-2 pr-3">Platform / Channel</th>
                  <th className="py-2 pr-3">Eligible</th>
                  <th className="py-2">Max Spend Cap</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {data.scopes.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 pr-3 font-mono text-indigo-300">{s.scope_code}</td>
                    <td className="py-2.5 pr-3 text-slate-200">{s.audience}</td>
                    <td className="py-2.5 pr-3 text-slate-400">
                      {s.platform} • {s.channel}
                    </td>
                    <td className="py-2.5 pr-3">
                      {s.eligible === 1 ? (
                        <span className="text-emerald-400">Yes</span>
                      ) : (
                        <span className="text-rose-400">No</span>
                      )}
                    </td>
                    <td className="py-2.5 font-mono text-white">
                      {s.max_spend_usd !== null && s.max_spend_usd !== undefined
                        ? `$${Number(s.max_spend_usd).toFixed(2)}`
                        : 'Uncapped'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 3: Ads & Creative Upload */}
      {activeTab === 'ads' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form
            onSubmit={handleAddAd}
            className="rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-3"
          >
            <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
              <Plus className="h-4 w-4 text-indigo-400" />
              Add or Update Ad Variant
            </h3>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Ad Code</label>
              <input
                required
                value={adCode}
                onChange={(e) => setAdCode(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Ad Copy</label>
              <textarea
                rows={3}
                value={adCopy}
                onChange={(e) => setAdCopy(e.target.value)}
                placeholder="Headline and primary ad text…"
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Call to Action (CTA)</label>
              <input
                value={adCta}
                onChange={(e) => setAdCta(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-1.5 text-xs text-white"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 hover:bg-indigo-500 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              Save Ad Variant
            </button>
          </form>

          <div className="lg:col-span-2 space-y-3">
            {data.ads.map((ad) => (
              <div
                key={ad.id}
                className="rounded-2xl bg-slate-900 border border-slate-800 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-indigo-300">{ad.ad_code}</span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase text-slate-300">
                      {ad.ad_source}
                    </span>
                    {ad.cta && (
                      <span className="rounded bg-indigo-500/15 px-2 py-0.5 text-[11px] text-indigo-200">
                        CTA: {ad.cta}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-300">{ad.ad_copy || 'No ad copy set.'}</p>
                  {ad.media_paths && ad.media_paths.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {ad.media_paths.map((mp, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1 rounded bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-mono text-emerald-300"
                        >
                          <ImageIcon className="h-3 w-3" />
                          {mp.split('/').pop()}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <label className="inline-flex items-center gap-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-200 cursor-pointer shrink-0">
                  <Upload className="h-3.5 w-3.5 text-indigo-400" />
                  {uploadingAdCode === ad.ad_code ? 'Uploading…' : 'Upload .jpg / .mp4'}
                  <input
                    type="file"
                    accept="image/*,video/mp4"
                    className="hidden"
                    onChange={(e) =>
                      void handleCreativeUpload(ad.ad_code, e.target.files?.[0] || null)
                    }
                  />
                </label>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab 4: Deliveries & Reports */}
      {activeTab === 'deliveries' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {/* Delivery Form */}
            <form
              onSubmit={handleAddDelivery}
              className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2.5"
            >
              <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                1. Add Delivery Spend Row
              </h4>
              <div className="grid grid-cols-3 gap-2">
                <input
                  required
                  value={delivCode}
                  onChange={(e) => setDelivCode(e.target.value)}
                  placeholder="del_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  required
                  value={delivScope}
                  onChange={(e) => setDelivScope(e.target.value)}
                  placeholder="sc_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  required
                  value={delivAd}
                  onChange={(e) => setDelivAd(e.target.value)}
                  placeholder="ad_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="date"
                  required
                  value={delivDate}
                  onChange={(e) => setDelivDate(e.target.value)}
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="number"
                  step="0.01"
                  required
                  value={spendUsd}
                  onChange={(e) => setSpendUsd(e.target.value)}
                  placeholder="Spend USD"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  required
                  value={impressions}
                  onChange={(e) => setImpressions(e.target.value)}
                  placeholder="Impressions"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="number"
                  required
                  value={clicks}
                  onChange={(e) => setClicks(e.target.value)}
                  placeholder="Clicks"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded-lg bg-indigo-600 hover:bg-indigo-500 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Add Delivery
              </button>
            </form>

            {/* Outcome Report Form */}
            <form
              onSubmit={handleAddOutcome}
              className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2.5"
            >
              <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                2. Add Outcome Report
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={repCode}
                  onChange={(e) => setRepCode(e.target.value)}
                  placeholder="out_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  required
                  value={repDeliv}
                  onChange={(e) => setRepDeliv(e.target.value)}
                  placeholder="del_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={repEvent}
                  onChange={(e) => setRepEvent(e.target.value)}
                  placeholder="purchase"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="number"
                  required
                  value={repCount}
                  onChange={(e) => setRepCount(e.target.value)}
                  placeholder="Conversions"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="date"
                  required
                  value={repReportedOn}
                  onChange={(e) => setRepReportedOn(e.target.value)}
                  title="Reported On"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="date"
                  required
                  value={repSettlesOn}
                  onChange={(e) => setRepSettlesOn(e.target.value)}
                  title="Settles On"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded-lg bg-emerald-600 hover:bg-emerald-500 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Add Outcome Report
              </button>
            </form>

            {/* Secondary Report Form */}
            <form
              onSubmit={handleAddSecondary}
              className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2.5"
            >
              <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                3. Add Secondary Quality Report
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={secCode}
                  onChange={(e) => setSecCode(e.target.value)}
                  placeholder="sec_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  required
                  value={secDeliv}
                  onChange={(e) => setSecDeliv(e.target.value)}
                  placeholder="del_1"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div>
                <input
                  required
                  value={secMetric}
                  onChange={(e) => setSecMetric(e.target.value)}
                  placeholder="refund_rate"
                  className="w-full rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="number"
                  required
                  value={secNum}
                  onChange={(e) => setSecNum(e.target.value)}
                  placeholder="Num"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="number"
                  required
                  value={secDen}
                  onChange={(e) => setSecDen(e.target.value)}
                  placeholder="Den"
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="date"
                  required
                  value={secReportedOn}
                  onChange={(e) => setSecReportedOn(e.target.value)}
                  className="rounded-lg bg-slate-950 border border-slate-800 px-2 py-1.5 text-xs text-white"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded-lg bg-amber-600 hover:bg-amber-500 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Add Secondary Guardrail
              </button>
            </form>
          </div>

          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5 overflow-x-auto">
            <h3 className="text-sm font-bold text-white mb-3">
              Recorded Deliveries ({data.deliveries.length})
            </h3>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3">Delivery</th>
                  <th className="py-2 pr-3">Ad</th>
                  <th className="py-2 pr-3">Scope</th>
                  <th className="py-2 pr-3">Date</th>
                  <th className="py-2 pr-3">Impressions</th>
                  <th className="py-2 pr-3">Clicks</th>
                  <th className="py-2">Spend USD</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {data.deliveries.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2 pr-3 font-mono text-indigo-300">{d.delivery_code}</td>
                    <td className="py-2 pr-3 font-semibold text-white">{d.ad_code}</td>
                    <td className="py-2 pr-3 text-slate-300">{d.scope_code}</td>
                    <td className="py-2 pr-3 text-slate-400">{d.delivery_date}</td>
                    <td className="py-2 pr-3 text-slate-300">{d.impressions.toLocaleString()}</td>
                    <td className="py-2 pr-3 text-slate-300">{d.clicks.toLocaleString()}</td>
                    <td className="py-2 font-mono text-emerald-300">${Number(d.spend_usd).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 5: Bulk CSV Import */}
      {activeTab === 'csv' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form
            onSubmit={handleCsvImport}
            className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4"
          >
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <FileSpreadsheet className="h-4 w-4 text-emerald-400" />
              Bulk Upload Campaign Data via CSV
            </h3>
            <p className="text-xs text-slate-400">
              Export performance tables from Meta Ads, Google Ads, or TikTok Ads into our simple CSV
              template format and upload them directly into your campaign.
            </p>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                1. Select Table Type
              </label>
              <select
                value={csvKind}
                onChange={(e) => setCsvKind(e.target.value)}
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-xs text-white"
              >
                {CSV_KINDS.map((k) => (
                  <option key={k.key} value={k.key}>
                    {k.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                2. Choose CSV File
              </label>
              <input
                type="file"
                accept=".csv,text/csv"
                required
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2 text-xs text-slate-300"
              />
            </div>

            <button
              type="submit"
              disabled={importingCsv || !csvFile}
              className="rounded-xl bg-emerald-600 hover:bg-emerald-500 px-5 py-2.5 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
            >
              {importingCsv ? 'Importing CSV…' : 'Upload & Merge CSV Rows'}
            </button>
          </form>

          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-3">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Download className="h-4 w-4 text-indigo-400" />
              Download Blank CSV Templates
            </h3>
            <p className="text-xs text-slate-400">
              Download pre-formatted header templates so your column names match automatically.
            </p>
            <div className="space-y-2 pt-1">
              {CSV_KINDS.map((k) => (
                <a
                  key={k.key}
                  href={api.getTemplateUrl(k.key)}
                  download={`${k.key}_template.csv`}
                  className="flex items-center justify-between rounded-xl bg-slate-950 hover:bg-slate-800/80 border border-slate-800 px-4 py-2.5 text-xs text-slate-200 transition"
                >
                  <span>{k.label}</span>
                  <span className="font-mono text-indigo-400">{k.key}_template.csv ↓</span>
                </a>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
