'use client'

interface Keyword {
  keyword: string
  keyword_count: number
}

const COLORS = [
  'text-blue-600',
  'text-indigo-600',
  'text-purple-600',
  'text-green-600',
  'text-teal-600',
  'text-sky-600',
]

export function KeywordCloud({ keywords }: { keywords: Keyword[] }) {
  if (keywords.length === 0) {
    return <p className="text-gray-400 text-sm italic">No keywords available</p>
  }

  const max = Math.max(...keywords.map((k) => k.keyword_count))
  const min = Math.min(...keywords.map((k) => k.keyword_count))
  const range = max - min || 1

  return (
    <div className="flex flex-wrap gap-x-3 gap-y-2 py-2">
      {keywords.map((kw, i) => {
        const normalized = (kw.keyword_count - min) / range
        const fontSize = 13 + normalized * 22 // 13px → 35px
        const opacity = 0.55 + normalized * 0.45 // 55% → 100%
        const colorClass = COLORS[i % COLORS.length]
        return (
          <span
            key={kw.keyword}
            className={`${colorClass} cursor-default hover:opacity-100 transition-opacity font-medium`}
            style={{ fontSize: `${fontSize}px`, opacity }}
            title={`${kw.keyword}: ${kw.keyword_count} occurrences`}
          >
            {kw.keyword}
          </span>
        )
      })}
    </div>
  )
}
