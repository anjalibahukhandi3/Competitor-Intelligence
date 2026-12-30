'use client'

import { useEffect, useRef, useState } from 'react'
import LoadingSpinner from '@/components/ui/LoadingSpinner'
import Button from '@/components/ui/Button'
import Modal from '@/components/ui/Modal'
import Tabs from '@/components/ui/Tabs'
import { usePicture } from '@/hooks/usePicture'
import { monitoringApi } from '@/services/api'
import { formatDateTime, pluralize } from '@/utils/helpers'

const VIEWS = [
  { id: 'slide', label: 'Slide' },
  { id: 'side', label: 'Side by side' },
]

/** Pictures of the pages in one check, next to the check before. */
export default function BeforeAfterModal({ snapshotId, onClose }) {
  const [comparison, setComparison] = useState(null)
  const [failed, setFailed] = useState(false)
  const [pageIndex, setPageIndex] = useState(0)

  useEffect(() => {
    if (!snapshotId) return
    let current = true
    setComparison(null)
    setFailed(false)
    setPageIndex(0)
    monitoringApi
      .compareSnapshot(snapshotId)
      .then((response) => current && setComparison(response.data))
      .catch(() => current && setFailed(true))
    return () => {
      current = false
    }
  }, [snapshotId])

  const page = comparison?.pages[pageIndex]
  const dates = comparison?.compared_with
    ? `${formatDateTime(comparison.compared_with)} and ${formatDateTime(comparison.taken_at)}`
    : comparison && `Taken ${formatDateTime(comparison.taken_at)}`

  return (
    <Modal
      isOpen={Boolean(snapshotId)}
      onClose={onClose}
      title="Before and after"
      subtitle={dates || undefined}
      maxWidth="max-w-5xl"
    >
      {failed ? (
        <p className="py-8 text-muted">This comparison could not be loaded.</p>
      ) : !comparison ? (
        <LoadingSpinner className="py-16" />
      ) : (
        <>
          {comparison.pages.length > 1 && (
            <div className="overflow-x-auto pb-1">
              <Tabs
                label="Page"
                active={pageIndex}
                onChange={setPageIndex}
                tabs={comparison.pages.map((item, index) => ({
                  id: index,
                  label: item.changed ? `${item.label} (changed)` : item.label,
                }))}
              />
            </div>
          )}
          {page && <PagePictures key={`${snapshotId}-${pageIndex}`} page={page} />}
        </>
      )}
    </Modal>
  )
}

function PagePictures({ page }) {
  const before = usePicture(page.before)
  const after = usePicture(page.after)
  const [view, setView] = useState(VIEWS[0].id)
  const [marked, setMarked] = useState(true)
  const [target, setTarget] = useState(0)
  const [ready, setReady] = useState(false)
  const scroller = useRef(null)
  const { after_areas: areas } = page

  const scrollTo = (index) => {
    const picture = scroller.current?.querySelector('[data-after]')
    if (!picture || !areas[index]) return
    scroller.current.scrollTop = Math.max(0, areas[index][1] * picture.clientHeight - 80)
    setTarget(index)
  }

  // Long pages open at the first change.
  useEffect(() => {
    if (ready) scrollTo(0)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, view])

  if (!page.after || after.failed) {
    return (
      <p className="mt-6 text-muted">
        There is no picture of this page. Pictures are taken with every check from now on.
      </p>
    )
  }
  if (!after.url || (page.before && !before.url && !before.failed)) {
    return <LoadingSpinner className="py-24" />
  }

  const newer = (
    <Picture
      data-after
      src={after.url}
      alt={`${page.label} after the change`}
      areas={marked ? areas : []}
      onLoad={() => setReady(true)}
    />
  )
  const older = before.url && (
    <Picture src={before.url} alt={`${page.label} before the change`} areas={marked ? page.before_areas : []} />
  )

  return (
    <div className="mt-6">
      {older && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <Tabs tabs={VIEWS} active={view} onChange={setView} label="View" />
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
            <span className="text-muted">
              {areas.length ? pluralize(areas.length, 'changed area') : 'No visible changes'}
            </span>
            {areas.length > 1 && (
              <Button variant="secondary" size="sm" onClick={() => scrollTo((target + 1) % areas.length)}>
                Next change
              </Button>
            )}
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={marked} onChange={(e) => setMarked(e.target.checked)} className="h-4 w-4 accent-ink" />
              Highlight changes
            </label>
          </div>
        </div>
      )}
      {!older ? (
        <>
          <p className="mb-4 text-muted">This is the first picture of this page. The next change will be shown against it.</p>
          <div ref={scroller} className="max-h-[65vh] overflow-y-auto rounded-control border border-line">{newer}</div>
        </>
      ) : view === 'side' ? (
        <div ref={scroller} tabIndex={0} aria-label="Both pictures" className="grid max-h-[65vh] grid-cols-2 gap-3 overflow-y-auto">
          <Labelled label="Before">{older}</Labelled>
          <Labelled label="After">{newer}</Labelled>
        </div>
      ) : (
        <Slider scrollerRef={scroller} older={older} newer={newer} />
      )}
    </div>
  )
}

function Labelled({ label, children }) {
  return (
    <div>
      <p className="sticky top-0 z-10 mb-2 bg-paper pb-1 text-sm font-semibold">{label}</p>
      {children}
    </div>
  )
}

/** The older picture on the left of a line that can be dragged over the newer one. */
function Slider({ scrollerRef, older, newer }) {
  const [position, setPosition] = useState(50)

  return (
    <>
      <label className="mb-3 flex items-center gap-3 text-sm font-semibold">
        Before
        <input
          type="range"
          min="0"
          max="100"
          value={position}
          onChange={(e) => setPosition(Number(e.target.value))}
          aria-label="How much of the older picture to show"
          className="min-w-0 flex-1 accent-ink"
        />
        After
      </label>
      <div
        ref={scrollerRef}
        tabIndex={0}
        aria-label="Both pictures on top of each other"
        className="max-h-[60vh] overflow-y-auto rounded-control border border-line"
      >
        <div
          className="relative cursor-ew-resize select-none"
          onPointerMove={(e) => {
            // A finger scrolls here; it uses the slider above.
            if (e.pointerType === 'touch') return
            const box = e.currentTarget.getBoundingClientRect()
            setPosition(Math.min(100, Math.max(0, ((e.clientX - box.left) / box.width) * 100)))
          }}
        >
          {newer}
          <div
            className="absolute inset-0 overflow-hidden bg-paper"
            style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}
          >
            {older}
          </div>
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 w-0.5 -translate-x-1/2 bg-danger"
            style={{ left: `${position}%` }}
          />
        </div>
      </div>
    </>
  )
}

function Picture({ src, alt, areas, onLoad, ...props }) {
  return (
    <div className="relative" {...props}>
      {/* A local blob: next/image has nothing to optimise. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src} alt={alt} onLoad={onLoad} draggable={false} className="block w-full" />
      {areas.map(([left, top, width, height]) => (
        <span
          key={`${left}-${top}`}
          aria-hidden="true"
          className="pointer-events-none absolute rounded-lg border-2 border-danger bg-mark/25"
          style={{
            left: `calc(${left * 100}% - 6px)`,
            top: `calc(${top * 100}% - 6px)`,
            width: `calc(${width * 100}% + 12px)`,
            height: `calc(${height * 100}% + 12px)`,
          }}
        />
      ))}
    </div>
  )
}
