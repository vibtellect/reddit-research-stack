import { gql } from '@/lib/graphql'
import { SubredditPanel } from '@/components/SubredditPanel'

interface ManagedSubreddit {
  id: number
  name: string
  language: string
  active: boolean
  last_scrape_at: string | null
  last_analysis_at: string | null
  created_at: string
}

export default async function ManagePage() {
  let subreddits: ManagedSubreddit[] = []
  let error: string | null = null

  try {
    const data = await gql<{ managed_subreddits: ManagedSubreddit[] }>(`
      query ManagedSubreddits {
        managed_subreddits(order_by: { created_at: asc }) {
          id
          name
          language
          active
          last_scrape_at
          last_analysis_at
          created_at
        }
      }
    `)
    subreddits = data.managed_subreddits
  } catch (e) {
    error = e instanceof Error ? e.message : 'Unknown error'
  }

  return (
    <div>
      <h1 className="text-2xl font-bold mb-2">Subreddit Management</h1>
      <p className="text-sm text-gray-500 mb-8">
        Manage tracked subreddits and trigger scrape/analysis jobs.
      </p>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 text-sm text-red-700">
          {error}
        </div>
      )}

      <SubredditPanel subreddits={subreddits} />
    </div>
  )
}
