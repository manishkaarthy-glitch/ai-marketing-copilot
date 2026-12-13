import React, { useState } from 'react'
import { Sparkles, ShieldCheck, BarChart3, Lock } from 'lucide-react'
import { supabase } from '../lib/supabase'

export const AuthPage: React.FC = () => {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setInfo(null)
    setLoading(true)
    try {
      if (mode === 'signup') {
        const { data, error: signUpError } = await supabase.auth.signUp({
          email,
          password,
        })
        if (signUpError) throw signUpError
        if (data.session) {
          setInfo('Account created! Signing you in…')
        } else {
          setInfo(
            'Account created! Please check your email inbox to confirm your address, then sign in.',
          )
          setMode('signin')
        }
      } else {
        const { error: signInError } = await supabase.auth.signInWithPassword({
          email,
          password,
        })
        if (signInError) throw signInError
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col lg:flex-row">
      {/* Left Brand Showcase */}
      <div className="lg:w-1/2 p-8 lg:p-16 flex flex-col justify-between bg-gradient-to-br from-indigo-950/70 via-slate-950 to-slate-950 border-b lg:border-b-0 lg:border-r border-slate-800">
        <div>
          <div className="inline-flex items-center gap-2.5 rounded-xl bg-indigo-500/15 border border-indigo-500/30 px-3.5 py-1.5 text-indigo-300 text-sm font-semibold">
            <Sparkles className="h-4 w-4" />
            AI Marketing Copilot
          </div>
          <h1 className="mt-8 text-3xl lg:text-5xl font-extrabold text-white tracking-tight leading-tight">
            Stop guessing where your next ad dollar goes.
          </h1>
          <p className="mt-4 text-base text-slate-300 max-w-xl leading-relaxed">
            Combine deterministic Python financial guardrails with Gemini multimodal reasoning.
            Prevent attribution leaks, enforce refund & bounce-rate caps, and generate auditable
            budget allocations in seconds.
          </p>

          <div className="mt-10 space-y-4 max-w-lg">
            <div className="flex items-start gap-3.5">
              <div className="rounded-lg bg-emerald-500/15 p-2 text-emerald-400 shrink-0">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-white">Zero Financial Hallucinations</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Python strictly computes CPA, net value, settlement cutoffs, and spend caps—Gemini
                  never guesses arithmetic.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3.5">
              <div className="rounded-lg bg-indigo-500/15 p-2 text-indigo-400 shrink-0">
                <BarChart3 className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-white">1-Click Sample Campaigns or Custom CSVs</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Explore 3 realistic multi-channel brand scenarios immediately, or upload your own
                  ads, deliveries, and `.jpg`/`.mp4` creatives.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3.5">
              <div className="rounded-lg bg-amber-500/15 p-2 text-amber-400 shrink-0">
                <Lock className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-white">Isolated Multi-Tenant Workspace</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Protected by Cloud Supabase PostgreSQL Row-Level Security so every workspace only
                  sees its own campaigns and media.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-10 text-xs text-slate-500">
          Powered by FastAPI • Deterministic Financial Guardrails • Google Gemini • Supabase RLS
        </div>
      </div>

      {/* Right Sign-In / Sign-Up Card */}
      <div className="lg:w-1/2 p-8 flex items-center justify-center">
        <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-800 p-8 shadow-2xl">
          <div className="flex rounded-xl bg-slate-950 p-1 border border-slate-800 mb-6">
            <button
              type="button"
              onClick={() => {
                setMode('signin')
                setError(null)
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                mode === 'signin'
                  ? 'bg-indigo-600 text-white shadow'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('signup')
                setError(null)
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                mode === 'signup'
                  ? 'bg-indigo-600 text-white shadow'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Create Free Account
            </button>
          </div>

          <h2 className="text-xl font-bold text-white">
            {mode === 'signin' ? 'Welcome back' : 'Create your workspace'}
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            {mode === 'signin'
              ? 'Sign in with your email and password to access your campaigns.'
              : 'Register with an email and password (minimum 6 characters).'}
          </p>

          {error && (
            <div className="mt-4 rounded-xl bg-rose-500/10 border border-rose-500/30 px-3.5 py-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}

          {info && (
            <div className="mt-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 px-3.5 py-2.5 text-xs text-emerald-300">
              {info}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Work or Personal Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-indigo-600 hover:bg-indigo-500 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition cursor-pointer disabled:opacity-50"
            >
              {loading
                ? 'Please wait…'
                : mode === 'signin'
                  ? 'Sign In to AI Marketing Copilot'
                  : 'Create Workspace'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
