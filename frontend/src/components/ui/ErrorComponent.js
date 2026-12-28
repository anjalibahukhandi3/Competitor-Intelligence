import Button from './Button'

export default function ErrorComponent({
  title = 'Something went wrong',
  message = 'An error occurred while loading this content.',
  onRetry,
}) {
  return (
    <div role="alert" className="border border-danger px-6 py-8 sm:px-10">
      <h3 className="text-lg text-danger">{title}</h3>
      <p className="mt-2 max-w-prose">{message}</p>
      {onRetry && (
        <Button variant="secondary" className="mt-6" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}
