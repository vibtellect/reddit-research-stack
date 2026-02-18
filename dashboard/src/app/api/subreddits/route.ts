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
  if (!res.ok) throw new Error(`Hasura request failed: ${res.status}`)
  const json = await res.json()
  if (json.errors) throw new Error(json.errors[0]?.message ?? 'GraphQL error')
  return json.data
}

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}))
  const { name, language } = body as { name?: string; language?: string }

  if (!name || !/^[a-zA-Z0-9_]+$/.test(name)) {
    return new Response('Invalid subreddit name', { status: 400 })
  }

  const lang = language === 'en' ? 'en' : 'de'

  try {
    const data = await hasura(
      `mutation AddSubreddit($name: String!, $language: String!) {
        insert_managed_subreddits_one(
          object: { name: $name, language: $language, active: true }
          on_conflict: { constraint: managed_subreddits_name_key, update_columns: [language, active] }
        ) {
          id name language active last_scrape_at last_analysis_at created_at
        }
      }`,
      { name, language: lang }
    )

    return Response.json({ subreddit: data.insert_managed_subreddits_one })
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'Unknown error'
    return new Response(msg, { status: 500 })
  }
}
