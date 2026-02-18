interface Signal {
  signal_key: string
  signal_label: string
  matched_posts: number
  matched_comments: number
  signal_score: number
}

const SIGNAL_COLORS: Record<string, string> = {
  pain_intensity: 'bg-red-500',
  willingness_to_pay: 'bg-green-500',
  switching_intent: 'bg-purple-500',
  urgency_deadline: 'bg-orange-500',
  compliance_risk: 'bg-yellow-500',
  trust_privacy: 'bg-blue-500',
}

const SIGNAL_BG: Record<string, string> = {
  pain_intensity: 'bg-red-100',
  willingness_to_pay: 'bg-green-100',
  switching_intent: 'bg-purple-100',
  urgency_deadline: 'bg-orange-100',
  compliance_risk: 'bg-yellow-100',
  trust_privacy: 'bg-blue-100',
}

export function SignalBars({ signals }: { signals: Signal[] }) {
  const maxScore = Math.max(...signals.map((s) => s.signal_score), 1)

  return (
    <div className="space-y-4">
      {signals.map((signal) => {
        const pct = Math.min(100, (signal.signal_score / maxScore) * 100)
        const barColor = SIGNAL_COLORS[signal.signal_key] ?? 'bg-gray-400'
        const bgColor = SIGNAL_BG[signal.signal_key] ?? 'bg-gray-100'
        return (
          <div key={signal.signal_key}>
            <div className="flex justify-between items-center mb-1">
              <span className="text-sm font-medium text-gray-700">{signal.signal_label}</span>
              <div className="text-xs text-gray-400 space-x-3">
                <span>{signal.matched_posts} posts</span>
                <span>{signal.matched_comments} comments</span>
                <span className="font-medium text-gray-600">{signal.signal_score.toFixed(1)}</span>
              </div>
            </div>
            <div className={`h-3 ${bgColor} rounded-full`}>
              <div
                className={`h-full ${barColor} rounded-full transition-all`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
