import { gql } from '@/lib/graphql'

interface PriorityScore {
  topic_key: string
  topic_label: string
  opportunity_score: number
  priority_tier: string
  demand_score: number
  pain_score: number
  monetization_score: number
  trust_risk_score: number
}

interface ScanRun {
  started_at: string
  status: string
  posts_scanned: number
  comments_scanned: number
}

interface ManagedSubreddit {
  name: string
  last_scrape_at: string | null
  active: boolean
}

const TIER_COLORS: Record<string, string> = {
  'Tier 1': 'bg-green-50 border-green-200',
  'Tier 2': 'bg-blue-50 border-blue-200',
  'Tier 3': 'bg-yellow-50 border-yellow-200',
  'Tier 4': 'bg-gray-50 border-gray-200',
}

const TIER_BADGE: Record<string, string> = {
  'Tier 1': 'bg-green-100 text-green-800',
  'Tier 2': 'bg-blue-100 text-blue-800',
  'Tier 3': 'bg-yellow-100 text-yellow-800',
  'Tier 4': 'bg-gray-100 text-gray-800',
}

export default async function OverviewPage() {
  let scores: PriorityScore[] = []
  let latestRun: ScanRun | null = null
  let subreddits: ManagedSubreddit[] = []
  let error: string | null = null

  try {
    const data = await gql<{
      topic_priority_scores: PriorityScore[]
      scan_runs: ScanRun[]
      managed_subreddits: ManagedSubreddit[]
    }>(`
      query MarketOverview {
        topic_priority_scores(
          distinct_on: topic_key
          order_by: [{ topic_key: asc }, { run_id: desc }]
        ) {
          topic_key
          topic_label
          opportunity_score
          priority_tier
          demand_score
          pain_score
          monetization_score
          trust_risk_score
        }
        scan_runs(order_by: { started_at: desc }, limit: 1) {
          started_at
          status
          posts_scanned
          comments_scanned
        }
        managed_subreddits(where: { active: { _eq: true } }) {
          name
          last_scrape_at
          active
        }
      }
    `)
    scores = [...data.topic_priority_scores].sort(
      (a, b) => b.opportunity_score - a.opportunity_score
    )
    latestRun = data.scan_runs[0] ?? null
    subreddits = data.managed_subreddits
  } catch (e) {
    error = e instanceof Error ? e.message : 'Unknown error'
  }

  const tiers = ['Tier 1', 'Tier 2', 'Tier 3', 'Tier 4']

  return (
    <div>
      {/* Header */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold">Market Overview</h1>
          {subreddits.length > 0 && (
            <p className="text-sm text-gray-500 mt-1">
              Tracking: {subreddits.map(s => `r/${s.name}`).join(', ')}
            </p>
          )}
        </div>
        <div className="text-sm text-gray-500 text-right">
          {latestRun ? (
            <>
              <div>
                Last scan:{' '}
                {new Date(latestRun.started_at).toLocaleDateString('de-DE', {
                  day: '2-digit',
                  month: '2-digit',
                  year: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </div>
              <div className="text-gray-400">
                {latestRun.posts_scanned} posts · {latestRun.comments_scanned} comments
              </div>
            </>
          ) : (
            <span>No scan data yet</span>
          )}
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 text-sm text-red-700">
          Connection error: {error}. Is Hasura running?
        </div>
      )}

      {scores.length === 0 ? (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-8 text-center">
          <p className="text-yellow-800 font-medium mb-2">No analysis data available yet</p>
          <p className="text-yellow-700 text-sm">
            Run the full pipeline to see market opportunities.
          </p>
        </div>
      ) : (
        <>
          {/* Tier Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 mb-8">
            {tiers.map((tier) => {
              const tierScores = scores.filter((s) => s.priority_tier === tier)
              return (
                <div
                  key={tier}
                  className={`border rounded-lg p-4 ${TIER_COLORS[tier] ?? 'bg-gray-50 border-gray-200'}`}
                >
                  <div className="flex items-center gap-2 mb-3">
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-bold ${TIER_BADGE[tier] ?? 'bg-gray-100 text-gray-800'}`}
                    >
                      {tier}
                    </span>
                    <span className="text-xs text-gray-500">{tierScores.length} topics</span>
                  </div>
                  <div className="space-y-2">
                    {tierScores.map((s) => (
                      <div
                        key={s.topic_key}
                        className="bg-white rounded p-2 border border-gray-200"
                      >
                        <div className="flex justify-between items-center">
                          <span className="text-xs font-medium truncate flex-1">{s.topic_label}</span>
                          <span className="text-sm font-bold ml-2 text-gray-800">
                            {s.opportunity_score.toFixed(0)}
                          </span>
                        </div>
                        <ScoreMiniBar
                          demand={s.demand_score}
                          pain={s.pain_score}
                          monetization={s.monetization_score}
                        />
                      </div>
                    ))}
                    {tierScores.length === 0 && (
                      <p className="text-xs text-gray-400 text-center py-2">No topics</p>
                    )}
                  </div>
                </div>
              )
            })}
          </div>

          {/* Full Table */}
          <div className="bg-white rounded-lg border shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b bg-gray-50">
              <h2 className="font-semibold text-sm text-gray-700">All Topics by Opportunity Score</h2>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-gray-50 border-b">
                <tr>
                  <th className="text-left px-4 py-3 font-medium text-gray-600">Topic</th>
                  <th className="text-right px-4 py-3 font-medium text-gray-600">Score</th>
                  <th className="text-right px-4 py-3 font-medium text-gray-600">Demand</th>
                  <th className="text-right px-4 py-3 font-medium text-gray-600">Pain</th>
                  <th className="text-right px-4 py-3 font-medium text-gray-600">Monetization</th>
                  <th className="text-center px-4 py-3 font-medium text-gray-600">Tier</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {scores.map((s) => (
                  <tr key={s.topic_key} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <span className="font-medium text-gray-900">
                        {s.topic_label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-bold">{s.opportunity_score.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right text-gray-600">{s.demand_score.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right text-gray-600">{s.pain_score.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right text-gray-600">{s.monetization_score.toFixed(1)}</td>
                    <td className="px-4 py-3 text-center">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-bold ${TIER_BADGE[s.priority_tier] ?? 'bg-gray-100 text-gray-800'}`}
                      >
                        {s.priority_tier}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

function ScoreMiniBar({
  demand,
  pain,
  monetization,
}: {
  demand: number
  pain: number
  monetization: number
}) {
  return (
    <div className="flex gap-1 mt-1.5">
      <div className="flex-1 h-1.5 bg-blue-100 rounded-full" title={`Demand: ${demand.toFixed(0)}`}>
        <div
          className="h-full bg-blue-400 rounded-full"
          style={{ width: `${Math.min(100, demand)}%` }}
        />
      </div>
      <div className="flex-1 h-1.5 bg-red-100 rounded-full" title={`Pain: ${pain.toFixed(0)}`}>
        <div
          className="h-full bg-red-400 rounded-full"
          style={{ width: `${Math.min(100, pain)}%` }}
        />
      </div>
      <div
        className="flex-1 h-1.5 bg-green-100 rounded-full"
        title={`Monetization: ${monetization.toFixed(0)}`}
      >
        <div
          className="h-full bg-green-400 rounded-full"
          style={{ width: `${Math.min(100, monetization)}%` }}
        />
      </div>
    </div>
  )
}
