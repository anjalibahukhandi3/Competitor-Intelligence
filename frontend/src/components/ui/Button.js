import LoadingSpinner from './LoadingSpinner'

const VARIANTS = {
  primary: 'press brand hover:bg-key-deep',
  secondary: 'press border border-line bg-paper text-ink hover:bg-panel',
  quiet: 'press text-ink underline decoration-edge underline-offset-4 hover:decoration-ink',
  // For the blue panels.
  light: 'press bg-white text-key-deep hover:bg-white/90',
  glass: 'press border border-white/35 text-white hover:bg-white/10',
  danger: 'press bg-danger text-ground hover:opacity-90',
}

const SIZES = {
  sm: 'min-h-9 rounded-control px-3 text-sm',
  md: 'min-h-10 rounded-control px-4',
}

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  type = 'button',
  loading = false,
  disabled = false,
  className = '',
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading}
      className={`relative inline-flex items-center justify-center whitespace-nowrap font-semibold disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {/* The label keeps its space while loading, so the button does not resize. */}
      <span className={loading ? 'invisible' : ''}>{children}</span>
      {loading && <LoadingSpinner size="sm" className="absolute inset-0" />}
    </button>
  )
}
