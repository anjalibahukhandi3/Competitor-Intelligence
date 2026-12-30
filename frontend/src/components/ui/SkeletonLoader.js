/** Placeholder rows shown while a list loads. */
export default function SkeletonLoader({ count = 3, height = '64px' }) {
  return (
    <div role="status" aria-label="Loading" className="surface divide-y divide-line">
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="flex flex-col justify-center gap-2" style={{ height }}>
          <div className="h-3 w-2/5 animate-pulse rounded-full bg-line" />
          <div className="h-3 w-3/5 animate-pulse rounded-full bg-panel" />
        </div>
      ))}
    </div>
  )
}
