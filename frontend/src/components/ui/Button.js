import LoadingSpinner from './LoadingSpinner'

const VARIANTS = {
  primary: 'border border-ink bg-ink text-paper hover:bg-ink/85',
  secondary: 'border border-edge bg-paper text-ink hover:border-ink hover:bg-panel',
  quiet: 'text-ink underline decoration-edge underline-offset-4 hover:decoration-ink',
  danger: 'border border-danger bg-danger text-paper hover:bg-danger/85',
}

const SIZES = {
  sm: 'min-h-8 px-3 text-sm',
  md: 'min-h-10 px-4 text-[15px]',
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
      className={`relative inline-flex items-center justify-center whitespace-nowrap rounded-[3px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {/* The label keeps its space while loading, so the button does not resize. */}
      <span className={loading ? 'invisible' : ''}>{children}</span>
      {loading && <LoadingSpinner size="sm" className="absolute inset-0" />}
    </button>
  )
}
