import { gql } from '@/lib/graphql'
import { KeywordCloud } from '@/components/KeywordCloud'
import { TrendLineChart } from '@/components/TrendLineChart'

interface KeywordRow {
  subreddit: string
  run_id: number
  topic_key: string
  topic_label: string
  week_start: string
  keyword: string
  keyword_count: number
}

interface ManagedSubreddit {
  name: string
}

const TOPICS = [
  { key: '', label: 'All Topics' },
  { key: 'taxes_accounting', label: 'Steuern & Buchhaltung' },
  { key: 'sales_acquisition', label: 'Kundengewinnung & Vertrieb' },
  { key: 'legal_compliance', label: 'Recht & Compliance' },
  { key: 'it_freelance_market', label: 'IT-/Freelance-Markt' },
  { key: 'liquidity_finance', label: 'Liquidität & Finanzierung' },
  { key: 'tools_automation', label: 'Tools & Automation' },
  { key: 'international_payments', label: 'International & Zahlungen' },
  { key: 'team_hr', label: 'Team & Hiring' },
  { key: 'funding_support', label: 'Förderung & Behörden' },
]

export default async function TrendsPage({
  searchParams,
}: {
  searchParams: Promise<{ topic?: string; weeks?: string; subreddit?: string }>
}) {
  const params = await searchParams
  const selectedTopic = params.topic ?? ''
  const selectedSubreddit = params.subreddit ?? ''
  const weeks = Math.min(24, Math.max(4, parseInt(params.weeks ?? '8', 10)))

  let keywords: KeywordRow[] = []
  let subreddits: ManagedSubreddit[] = []
  let error: string | null = null

  try {
    // Build where clause dynamically
    const conditions: string[] = []
    if (selectedTopic) conditions.push(`{ topic_key: { _eq: "${selectedTopic}" } }`)
    if (selectedSubreddit) conditions.push(`{ subreddit: { _eq: "${selectedSubreddit}" } }`)
    const whereClause = conditions.length
      ? `where: { _and: [${conditions.join(', ')}] }`
      : ''

    const data = await gql<{
      keyword_topic_weekly: KeywordRow[]
      managed_subreddits: ManagedSubreddit[]
    }>(`
      query KeywordTrends {
        keyword_topic_weekly(
          ${whereClause}
          order_by: [{ week_start: desc }, { keyword_count: desc }]
          limit: 2000
        ) {
          subreddit
          run_id
          topic_key
          topic_label
          week_start
          keyword
          keyword_count
        }
        managed_subreddits(where: { active: { _eq: true } }, order_by: { name: asc }) {
          name
        }
      }
    `)
    keywords = data.keyword_topic_weekly
    subreddits = data.managed_subreddits
  } catch (e) {
    error = e instanceof Error ? e.message : 'Unknown error'
  }

  // Filter to the requested number of weeks
  const allWeeks = [...new Set(keywords.map((k) => k.week_start))].sort().reverse()
  const selectedWeeks = new Set(allWeeks.slice(0, weeks))
  const filtered = keywords.filter((k) => selectedWeeks.has(k.week_start))

  // Aggregate keyword totals for word cloud
  const totals = new Map<string, number>()
  for (const row of filtered) {
    totals.set(row.keyword, (totals.get(row.keyword) ?? 0) + row.keyword_count)
  }
  const cloudKeywords = [...totals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 40)
    .map(([keyword, keyword_count]) => ({ keyword, keyword_count }))

  // Top 5 keywords for trend chart
  const top5 = cloudKeywords.slice(0, 5).map((k) => k.keyword)
  const weeksSorted = [...selectedWeeks].sort()

  const chartData = weeksSorted.map((week) => {
    const entry: Record<string, string | number> = { week }
    for (const kw of top5) {
      const row = filtered.find((r) => r.week_start === week && r.keyword === kw)
      entry[kw] = row?.keyword_count ?? 0
    }
    return entry
  })

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Keyword Trends</h1>

      {/* Filters */}
      <form method="get" className="flex gap-4 mb-8 flex-wrap">
        {subreddits.length > 1 && (
          <div>
            <label className="block text-xs text-gray-500 mb-1">Subreddit</label>
            <select
              name="subreddit"
              defaultValue={selectedSubreddit}
              className="border rounded px-3 py-2 text-sm bg-white"
            >
              <option value="">All Subreddits</option>
              {subreddits.map((s) => (
                <option key={s.name} value={s.name}>
                  r/{s.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label className="block text-xs text-gray-500 mb-1">Topic</label>
          <select
            name="topic"
            defaultValue={selectedTopic}
            className="border rounded px-3 py-2 text-sm bg-white"
          >
            {TOPICS.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Time Range</label>
          <select
            name="weeks"
            defaultValue={String(weeks)}
            className="border rounded px-3 py-2 text-sm bg-white"
          >
            <option value="4">Last 4 weeks</option>
            <option value="8">Last 8 weeks</option>
            <option value="12">Last 12 weeks</option>
            <option value="24">Last 24 weeks</option>
          </select>
        </div>
        <div className="flex items-end">
          <button
            type="submit"
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700"
          >
            Apply
          </button>
        </div>
      </form>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 text-sm text-red-700">
          {error}
        </div>
      )}

      {keywords.length === 0 ? (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-8 text-center">
          <p className="text-yellow-800 font-medium">No keyword data available</p>
          <p className="text-yellow-700 text-sm mt-1">
            Run topic analysis to populate keyword trends.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="bg-white rounded-lg border shadow-sm p-6">
            <h2 className="font-semibold text-gray-800 mb-4">
              Top Keywords
              <span className="text-xs font-normal text-gray-400 ml-2">
                (last {weeks} weeks{selectedSubreddit ? ` · r/${selectedSubreddit}` : ''}, size = frequency)
              </span>
            </h2>
            <KeywordCloud keywords={cloudKeywords} />
          </div>

          {top5.length > 0 && chartData.length > 1 && (
            <div className="bg-white rounded-lg border shadow-sm p-6">
              <h2 className="font-semibold text-gray-800 mb-4">Top 5 Keywords Over Time</h2>
              <TrendLineChart data={chartData} keywords={top5} />
            </div>
          )}

          <div className="bg-white rounded-lg border shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b bg-gray-50">
              <h2 className="font-semibold text-sm text-gray-700">Keyword Frequency</h2>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-gray-50 border-b">
                <tr>
                  <th className="text-left px-4 py-3 font-medium text-gray-600">Keyword</th>
                  <th className="text-right px-4 py-3 font-medium text-gray-600">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {cloudKeywords.map((kw) => (
                  <tr key={kw.keyword} className="hover:bg-gray-50">
                    <td className="px-4 py-2.5 font-medium">{kw.keyword}</td>
                    <td className="px-4 py-2.5 text-right text-gray-600">{kw.keyword_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
