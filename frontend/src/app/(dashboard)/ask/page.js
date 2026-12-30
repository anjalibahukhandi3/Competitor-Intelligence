'use client'

import { useEffect, useRef, useState } from 'react'
import Button from '@/components/ui/Button'
import PageHeader from '@/components/ui/PageHeader'
import { askApi } from '@/services/api'
import { formatDate, getErrorMessage, pluralize } from '@/utils/helpers'

const EXAMPLES = [
  'Who raised prices this month?',
  'Which competitor is hiring the most?',
  'Who has a free plan?',
  'What changed in the last two weeks?',
]

/** The API uses at most this many earlier questions. */
const REMEMBERED = 5

export default function AskPage() {
  const [turns, setTurns] = useState([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const endRef = useRef(null)

  useEffect(() => {
    if (turns.length) endRef.current?.scrollIntoView({ block: 'end' })
  }, [turns])

  const ask = async (text) => {
    const asked = text.trim()
    if (asked.length < 3 || loading) return
    const earlier = turns
      .filter((turn) => turn.answer)
      .slice(-REMEMBERED)
      .map(({ question: q, answer }) => ({ question: q, answer: answer.slice(0, 4000) }))
    const before = turns.filter((turn) => !(turn.error && turn.question === asked))
    setTurns([...before, { question: asked }])
    setQuestion('')
    setLoading(true)
    try {
      const { data } = await askApi.ask(asked, earlier)
      setTurns([...before, { question: asked, ...data }])
    } catch (err) {
      setTurns([...before, { question: asked, error: getErrorMessage(err) }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Ask your data"
        description="Answers come only from your saved prices, changes and reports."
        actions={
          turns.length > 0 && (
            <Button variant="secondary" onClick={() => setTurns([])} disabled={loading}>
              Start over
            </Button>
          )
        }
      />

      {turns.length === 0 && (
        <ul className="mb-8 grid gap-3 sm:grid-cols-2">
          {EXAMPLES.map((example) => (
            <li key={example}>
              <button
                type="button"
                onClick={() => ask(example)}
                className="surface h-full w-full p-5 text-left font-medium hover:bg-panel"
              >
                {example}
              </button>
            </li>
          ))}
        </ul>
      )}

      <ol aria-live="polite" className="space-y-8">
        {turns.map((turn, index) => (
          <li key={index}>
            <h2 className="ml-auto w-fit max-w-[85%] brand rounded-control px-5 py-3 text-base">
              {turn.question}
            </h2>
            <div className="mt-4">
              {turn.error ? (
                <div role="alert">
                  <p className="text-danger">{turn.error}</p>
                  <Button variant="secondary" size="sm" className="mt-3" disabled={loading} onClick={() => ask(turn.question)}>
                    Try again
                  </Button>
                </div>
              ) : turn.answer ? (
                <Answer turn={turn} />
              ) : (
                <p className="animate-pulse text-muted">Looking through your data…</p>
              )}
            </div>
          </li>
        ))}
      </ol>

      <form
        onSubmit={(e) => {
          e.preventDefault()
          ask(question)
        }}
        className="surface sticky bottom-4 mt-8 flex gap-3 p-3 shadow-lg shadow-ink/10"
      >
        <input
          aria-label="Your question"
          placeholder="Ask about prices, changes or hiring"
          maxLength={500}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="field min-w-0 flex-1"
        />
        <Button type="submit" loading={loading} disabled={question.trim().length < 3}>
          Ask
        </Button>
      </form>
      <div ref={endRef} />
    </div>
  )
}

function Answer({ turn }) {
  return (
    <>
      <p className="whitespace-pre-line text-lg leading-relaxed">{turn.answer}</p>
      {turn.sources.length > 0 && (
        <details open={turn.sources.length <= 3} className="mt-4 text-sm">
          <summary className="cursor-pointer text-muted hover:text-ink">
            Based on {pluralize(turn.sources.length, 'record')}
          </summary>
          <ul className="mt-3 space-y-2">
            {turn.sources.map((source, index) => (
              <li key={index} className="rounded-control bg-panel px-4 py-3">
                <span className="font-semibold">{source.company_name}</span>
                <span className="text-muted">, {formatDate(source.at)}</span>
                <p className="mt-0.5 line-clamp-3">{source.text}</p>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  )
}
