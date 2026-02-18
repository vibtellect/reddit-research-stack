interface Subcluster {
  subcluster_key: string
  subcluster_label: string
  posts_count: number
  comments_count: number
  share_posts_in_topic: number
  first_seen: string
  last_seen: string
}

export function SubclusterTable({ subclusters }: { subclusters: Subcluster[] }) {
  return (
    <table className="w-full text-sm">
      <thead className="bg-gray-50 border-b">
        <tr>
          <th className="text-left px-4 py-3 font-medium text-gray-600">Subcluster</th>
          <th className="text-right px-4 py-3 font-medium text-gray-600">Posts</th>
          <th className="text-right px-4 py-3 font-medium text-gray-600">Share</th>
          <th className="text-right px-4 py-3 font-medium text-gray-600">First seen</th>
          <th className="text-right px-4 py-3 font-medium text-gray-600">Last seen</th>
        </tr>
      </thead>
      <tbody className="divide-y">
        {subclusters.map((sc) => (
          <tr key={sc.subcluster_key} className="hover:bg-gray-50">
            <td className="px-4 py-3">
              <div className="font-medium">{sc.subcluster_label}</div>
              <div className="text-xs text-gray-400 font-mono">{sc.subcluster_key}</div>
            </td>
            <td className="px-4 py-3 text-right">{sc.posts_count}</td>
            <td className="px-4 py-3 text-right">
              <div className="flex items-center justify-end gap-2">
                <div className="w-16 h-2 bg-gray-100 rounded-full">
                  <div
                    className="h-full bg-blue-400 rounded-full"
                    style={{ width: `${Math.min(100, sc.share_posts_in_topic * 100)}%` }}
                  />
                </div>
                <span className="text-gray-600">
                  {(sc.share_posts_in_topic * 100).toFixed(1)}%
                </span>
              </div>
            </td>
            <td className="px-4 py-3 text-right text-gray-500">{sc.first_seen}</td>
            <td className="px-4 py-3 text-right text-gray-500">{sc.last_seen}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
