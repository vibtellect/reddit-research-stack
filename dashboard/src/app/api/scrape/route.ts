export const dynamic = 'force-dynamic'

const HASURA_URL = process.env.HASURA_URL ?? 'http://localhost:8080/v1/graphql'
const HASURA_SECRET = process.env.HASURA_ADMIN_SECRET ?? 'devsecret'

async function hasura(query: string, variables: Record<string, unknown>) {
  const res = await fetch(HASURA_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-hasura-admin-secret': HASURA_SECRET,
    },
    body: JSON.stringify({ query, variables }),
  })
  if (!res.ok) throw new Error(`Hasura error: ${res.status}`)
  const json = await res.json()
  if (json.errors) throw new Error(json.errors[0]?.message ?? 'GraphQL error')
  return json.data
}

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}))
  const { subreddit, startDate, endDate, maxPosts } = body as {
    subreddit?: string
    startDate?: string
    endDate?: string
    maxPosts?: number
  }

  if (!subreddit || !/^[a-zA-Z0-9_]+$/.test(subreddit)) {
    return new Response(JSON.stringify({ error: 'Invalid subreddit name' }), {
      status: 400,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  const params: Record<string, unknown> = {}
  if (startDate) params.start_date = startDate
  if (endDate) params.end_date = endDate
  if (maxPosts) params.max_posts = maxPosts

  try {
    const data = await hasura(
      `mutation QueueScrape($subreddit: String!, $params: jsonb!) {
        insert_pipeline_jobs_one(object: {
          job_type: "scrape"
          subreddit: $subreddit
          params: $params
        }) { id status created_at }
      }`,
      { subreddit, params }
    )
    return Response.json({ jobId: data.insert_pipeline_jobs_one.id })
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'Unknown error'
    return new Response(JSON.stringify({ error: msg }), {
      status: 500,
      headers: { 'Content-Type': 'application/json' },
    })
  }
}
