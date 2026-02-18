export const dynamic = 'force-dynamic'

const HASURA_URL = process.env.HASURA_URL ?? 'http://localhost:8080/v1/graphql'
const HASURA_SECRET = process.env.HASURA_ADMIN_SECRET ?? 'devsecret'

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  const jobId = parseInt(id, 10)

  if (!Number.isFinite(jobId)) {
    return new Response('Invalid job ID', { status: 400 })
  }

  const res = await fetch(HASURA_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-hasura-admin-secret': HASURA_SECRET,
    },
    body: JSON.stringify({
      query: `query GetJob($id: bigint!) {
        pipeline_jobs_by_pk(id: $id) {
          id status job_type subreddit attempt
          started_at finished_at log_excerpt created_at
        }
      }`,
      variables: { id: jobId },
    }),
    cache: 'no-store',
  })

  if (!res.ok) {
    return new Response('Hasura error', { status: 502 })
  }

  const json = await res.json()
  const job = json.data?.pipeline_jobs_by_pk

  if (!job) {
    return new Response('Job not found', { status: 404 })
  }

  return Response.json(job)
}
