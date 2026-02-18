import { gql } from '@/lib/graphql'
import Link from 'next/link'
import { SignalBars } from '@/components/SignalBars'
import { SubclusterTable } from '@/components/SubclusterTable'

interface SignalRollup {
  signal_key: string
  signal_label: string
  matched_posts: number
  matched_comments: number
  signal_score: number
}

interface SubclusterRollup {
  subcluster_key: string
  subcluster_label: string
  posts_count: number
  comments_count: number
  share_posts_in_topic: number
  first_seen: string
  last_seen: string
}

interface TopicExample {
  post_id: string
  post_date: string
  title: string
  permalink: string
  num_comments: number
  score: number
  sample_comment: string | null
}

interface PriorityScore {
  opportunity_score: number
  priority_tier: string
  demand_score: number
  pain_score: number
  monetization_score: number
  trust_risk_score: number
}

const TIER_BADGE: Record<string, string> = {
  'Tier 1': 'bg-green-100 text-green-800',
  'Tier 2': 'bg-blue-100 text-blue-800',
  'Tier 3': 'bg-yellow-100 text-yellow-800',
  'Tier 4': 'bg-gray-100 text-gray-800',
}

export default async function TopicPage({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params

  let signals: SignalRollup[] = []
  let subclusters: SubclusterRollup[] = []
  let examples: TopicExample[] = []
  let score: PriorityScore | null = null
  let topicLabel = key
  let error: string | null = null

  try {
    const data = await gql<{
      topic_signal_rollups: SignalRollup[]
      topic_subcluster_rollups: SubclusterRollup[]
      topic_examples: TopicExample[]
      topic_priority_scores: PriorityScore[]
      topic_overview: { topic_label: string; posts_count: number; comments_count: number }[]
    }>(`
      query TopicDetail($key: String!) {
        topic_signal_rollups(
          distinct_on: signal_key
          order_by: [{ signal_key: asc }, { run_id: desc }]
          where: { topic_key: { _eq: $key } }
        ) {
          signal_key
          signal_label
          matched_posts
          matched_comments
          signal_score
        }
        topic_subcluster_rollups(
          distinct_on: subcluster_key
          order_by: [{ subcluster_key: asc }, { run_id: desc }]
          where: { topic_key: { _eq: $key } }
        ) {
          subcluster_key
          subcluster_label
          posts_count
          comments_count
          share_posts_in_topic
          first_seen
          last_seen
        }
        topic_examples(
          order_by: [{ run_id: desc }, { num_comments: desc }]
          where: { topic_key: { _eq: $key } }
          limit: 3
        ) {
          post_id
          post_date
          title
          permalink
          num_comments
          score
          sample_comment
        }
        topic_priority_scores(
          distinct_on: topic_key
          order_by: [{ topic_key: asc }, { run_id: desc }]
          where: { topic_key: { _eq: $key } }
        ) {
          opportunity_score
          priority_tier
          demand_score
          pain_score
          monetization_score
          trust_risk_score
        }
        topic_overview(
          distinct_on: topic_key
          order_by: [{ topic_key: asc }, { run_id: desc }]
          where: { topic_key: { _eq: $key } }
        ) {
          topic_label
          posts_count
          comments_count
        }
      }
    `, { key })

    signals = data.topic_signal_rollups
    subclusters = [...data.topic_subcluster_rollups].sort(
      (a, b) => b.posts_count - a.posts_count
    )
    examples = data.topic_examples
    score = data.topic_priority_scores[0] ?? null
    const overview = data.topic_overview[0]
    if (overview) topicLabel = overview.topic_label
  } catch (e) {
    error = e instanceof Error ? e.message : 'Unknown error'
  }

  return (
    <div>
      {/* Breadcrumb */}
      <div className="text-sm text-gray-500 mb-4">
        <Link href="/" className="hover:underline">Market Overview</Link>
        <span className="mx-2">›</span>
        <span>{topicLabel}</span>
      </div>

      {/* Hero */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold">{topicLabel}</h1>
          <p className="text-sm text-gray-500 mt-1 font-mono">{key}</p>
        </div>
        {score && (
          <div className="text-right">
            <div className="flex items-center gap-3 justify-end mb-1">
              <span
                className={`px-3 py-1 rounded-full text-sm font-bold ${TIER_BADGE[score.priority_tier] ?? 'bg-gray-100 text-gray-800'}`}
              >
                {score.priority_tier}
              </span>
              <span className="text-3xl font-bold text-gray-800">
                {score.opportunity_score.toFixed(1)}
              </span>
            </div>
            <p className="text-xs text-gray-400">opportunity score</p>
          </div>
        )}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left column: signals + subclusters */}
        <div className="lg:col-span-2 space-y-6">
          {/* Signal Bars */}
          {signals.length > 0 && (
            <div className="bg-white rounded-lg border shadow-sm p-6">
              <h2 className="font-semibold text-gray-800 mb-4">Market Signals</h2>
              <SignalBars signals={signals} />
            </div>
          )}

          {/* Subcluster Table */}
          {subclusters.length > 0 && (
            <div className="bg-white rounded-lg border shadow-sm overflow-hidden">
              <div className="px-6 py-4 border-b">
                <h2 className="font-semibold text-gray-800">Subclusters</h2>
              </div>
              <SubclusterTable subclusters={subclusters} />
            </div>
          )}
        </div>

        {/* Right column: score breakdown + examples */}
        <div className="space-y-6">
          {/* Score Breakdown */}
          {score && (
            <div className="bg-white rounded-lg border shadow-sm p-6">
              <h2 className="font-semibold text-gray-800 mb-4">Score Breakdown</h2>
              <div className="space-y-3">
                <ScoreRow label="Demand" value={score.demand_score} color="blue" weight="45%" />
                <ScoreRow label="Pain" value={score.pain_score} color="red" weight="35%" />
                <ScoreRow label="Monetization" value={score.monetization_score} color="green" weight="20%" />
                <ScoreRow label="Trust Risk" value={score.trust_risk_score} color="orange" weight="-15%" />
              </div>
            </div>
          )}

          {/* Example Posts */}
          {examples.length > 0 && (
            <div className="bg-white rounded-lg border shadow-sm p-6">
              <h2 className="font-semibold text-gray-800 mb-4">Top Posts</h2>
              <div className="space-y-4">
                {examples.map((ex) => (
                  <div key={ex.post_id} className="border-b pb-4 last:border-0 last:pb-0">
                    <a
                      href={ex.permalink}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm font-medium text-blue-600 hover:underline line-clamp-2"
                    >
                      {ex.title}
                    </a>
                    <div className="text-xs text-gray-400 mt-1">
                      {ex.post_date} · {ex.num_comments} comments · score {ex.score}
                    </div>
                    {ex.sample_comment && (
                      <p className="text-xs text-gray-600 mt-1 italic line-clamp-2">
                        &quot;{ex.sample_comment}&quot;
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function ScoreRow({
  label,
  value,
  color,
  weight,
}: {
  label: string
  value: number
  color: string
  weight: string
}) {
  const colorMap: Record<string, string> = {
    blue: 'bg-blue-400',
    red: 'bg-red-400',
    green: 'bg-green-400',
    orange: 'bg-orange-400',
  }
  return (
    <div>
      <div className="flex justify-between text-sm mb-1">
        <span className="text-gray-600">
          {label}
          <span className="text-xs text-gray-400 ml-1">({weight})</span>
        </span>
        <span className="font-medium">{value.toFixed(1)}</span>
      </div>
      <div className="h-2 bg-gray-100 rounded-full">
        <div
          className={`h-full ${colorMap[color]} rounded-full`}
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
    </div>
  )
}
