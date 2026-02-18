'use client'

import { useCallback, useEffect, useRef, useState } from 'react'

interface ManagedSubreddit {
  id: number
  name: string
  language: string
  active: boolean
  last_scrape_at: string | null
  last_analysis_at: string | null
  created_at: string
}

interface Job {
  id: number
  status: 'queued' | 'running' | 'success' | 'failed' | 'cancelled'
  job_type: string
  subreddit: string
  attempt: number
  started_at: string | null
  finished_at: string | null
  log_excerpt: string | null
  created_at: string
}

const STATUS_BADGE: Record<string, string> = {
  queued: 'bg-gray-100 text-gray-600',
  running: 'bg-blue-100 text-blue-700',
  success: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
  cancelled: 'bg-yellow-100 text-yellow-700',
}

export function SubredditPanel({ subreddits: initial }: { subreddits: ManagedSubreddit[] }) {
  const [subreddits, setSubreddits] = useState(initial)
  const [newName, setNewName] = useState('')
  const [newLang, setNewLang] = useState('de')
  const [adding, setAdding] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
  const [activeJob, setActiveJob] = useState<Job | null>(null)
  const [jobError, setJobError] = useState<string | null>(null)
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const pollJob = useCallback(async (jobId: number) => {
    try {
      const res = await fetch(`/api/jobs/${jobId}`)
      if (!res.ok) return
      const job: Job = await res.json()
      setActiveJob(job)
      if (job.status === 'queued' || job.status === 'running') {
        pollRef.current = setTimeout(() => pollJob(jobId), 2500)
      }
    } catch {
      // keep polling on transient errors
      pollRef.current = setTimeout(() => pollJob(jobId), 5000)
    }
  }, [])

  useEffect(() => {
    return () => {
      if (pollRef.current) clearTimeout(pollRef.current)
    }
  }, [])

  async function startJob(subredditName: string, type: 'scrape' | 'analyze' | 'full_pipeline') {
    if (pollRef.current) clearTimeout(pollRef.current)
    setActiveJob(null)
    setJobError(null)

    const endpoint = type === 'scrape' ? '/api/scrape' : '/api/analyze'
    const body = type === 'scrape'
      ? { subreddit: subredditName }
      : { subreddit: subredditName, jobType: type }

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const json = await res.json()
      if (!res.ok || json.error) {
        setJobError(json.error ?? `HTTP ${res.status}`)
        return
      }
      pollJob(json.jobId)
    } catch (err) {
      setJobError(err instanceof Error ? err.message : 'Request failed')
    }
  }

  async function addSubreddit(e: React.FormEvent) {
    e.preventDefault()
    if (!newName.trim()) return
    if (!/^[a-zA-Z0-9_]+$/.test(newName)) {
      setAddError('Only letters, digits, and underscores allowed')
      return
    }
    setAdding(true)
    setAddError(null)
    try {
      const res = await fetch('/api/subreddits', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newName.trim(), language: newLang }),
      })
      if (!res.ok) {
        setAddError(await res.text())
        return
      }
      const { subreddit } = await res.json()
      setSubreddits((prev) => [...prev, subreddit])
      setNewName('')
    } catch (err) {
      setAddError(err instanceof Error ? err.message : 'Request failed')
    } finally {
      setAdding(false)
    }
  }

  function formatDate(iso: string | null) {
    if (!iso) return '—'
    return new Date(iso).toLocaleString('de-DE', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    })
  }

  const isRunning = activeJob?.status === 'queued' || activeJob?.status === 'running'

  return (
    <div className="space-y-6">
      {/* Subreddit List */}
      <div className="bg-white rounded-lg border shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b bg-gray-50">
          <h2 className="font-semibold text-gray-800">Tracked Subreddits</h2>
        </div>
        {subreddits.length === 0 ? (
          <p className="px-6 py-8 text-gray-400 text-sm text-center">No subreddits configured</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Subreddit</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Lang</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Last Scrape</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Last Analysis</th>
                <th className="text-right px-4 py-3 font-medium text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {subreddits.map((sr) => (
                <tr key={sr.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">
                    r/{sr.name}
                    {!sr.active && (
                      <span className="ml-2 text-xs text-gray-400">(inactive)</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded bg-gray-100 text-gray-600 text-xs">
                      {sr.language}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500 text-xs">{formatDate(sr.last_scrape_at)}</td>
                  <td className="px-4 py-3 text-gray-500 text-xs">{formatDate(sr.last_analysis_at)}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex gap-2 justify-end">
                      <button
                        onClick={() => startJob(sr.name, 'scrape')}
                        disabled={isRunning}
                        className="px-3 py-1.5 bg-blue-600 text-white text-xs rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                        title="Scrape new posts"
                      >
                        Scrape
                      </button>
                      <button
                        onClick={() => startJob(sr.name, 'analyze')}
                        disabled={isRunning}
                        className="px-3 py-1.5 bg-purple-600 text-white text-xs rounded hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed"
                        title="Run topic → market → priority analysis"
                      >
                        Analyse
                      </button>
                      <button
                        onClick={() => startJob(sr.name, 'full_pipeline')}
                        disabled={isRunning}
                        className="px-3 py-1.5 bg-green-600 text-white text-xs rounded hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
                        title="Scrape + full analysis pipeline"
                      >
                        Full
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Job Status */}
      {(activeJob || jobError) && (
        <div className="bg-white rounded-lg border shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b bg-gray-50 flex items-center justify-between">
            <h2 className="font-semibold text-gray-800">
              Job {activeJob ? `#${activeJob.id}: ${activeJob.job_type}` : ''} · r/{activeJob?.subreddit}
            </h2>
            <div className="flex items-center gap-3">
              {activeJob && (
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${STATUS_BADGE[activeJob.status] ?? 'bg-gray-100 text-gray-600'}`}>
                  {activeJob.status}
                  {isRunning && (
                    <span className="inline-block w-1.5 h-1.5 rounded-full bg-current ml-1.5 animate-pulse" />
                  )}
                </span>
              )}
              {jobError && (
                <span className="text-sm text-red-600">{jobError}</span>
              )}
              <button
                onClick={() => {
                  if (pollRef.current) clearTimeout(pollRef.current)
                  setActiveJob(null)
                  setJobError(null)
                }}
                className="text-gray-400 hover:text-gray-600 text-xl leading-none"
              >
                ×
              </button>
            </div>
          </div>
          {activeJob && (
            <div className="p-4">
              <div className="flex gap-6 text-xs text-gray-500 mb-3">
                {activeJob.started_at && (
                  <span>Started: {formatDate(activeJob.started_at)}</span>
                )}
                {activeJob.finished_at && (
                  <span>Finished: {formatDate(activeJob.finished_at)}</span>
                )}
                <span>Attempt: {activeJob.attempt}</span>
              </div>
              {activeJob.log_excerpt ? (
                <pre className="text-xs font-mono bg-gray-900 text-gray-100 rounded p-4 max-h-72 overflow-y-auto whitespace-pre-wrap">
                  {activeJob.log_excerpt}
                </pre>
              ) : isRunning ? (
                <p className="text-sm text-gray-400 italic">Job is queued/running — log will appear when finished.</p>
              ) : null}
            </div>
          )}
        </div>
      )}

      {/* Add Subreddit */}
      <div className="bg-white rounded-lg border shadow-sm p-6">
        <h2 className="font-semibold text-gray-800 mb-4">Add Subreddit</h2>
        <form onSubmit={addSubreddit} className="flex gap-3 items-end flex-wrap">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Subreddit name</label>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g. Existenzgruender"
              className="border rounded px-3 py-2 text-sm w-52 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Language</label>
            <select
              value={newLang}
              onChange={(e) => setNewLang(e.target.value)}
              className="border rounded px-3 py-2 text-sm bg-white"
            >
              <option value="de">German (de)</option>
              <option value="en">English (en)</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={adding || !newName.trim()}
            className="px-4 py-2 bg-green-600 text-white text-sm rounded hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {adding ? 'Adding…' : 'Add'}
          </button>
        </form>
        {addError && <p className="mt-2 text-sm text-red-600">{addError}</p>}
        <p className="mt-3 text-xs text-gray-400">
          After adding, use Scrape to collect posts and Analyse to run the full pipeline.
          Jobs are executed by the background runner service.
        </p>
      </div>
    </div>
  )
}
