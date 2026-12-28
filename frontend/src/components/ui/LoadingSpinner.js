const SIZES = {
  sm: 'h-4 w-4',
  md: 'h-6 w-6',
}

export default function LoadingSpinner({ size = 'md', className = '' }) {
  return (
    <span role="status" aria-label="Loading" className={`flex items-center justify-center ${className}`}>
      <span
        className={`${SIZES[size]} animate-spin rounded-full border-2 border-current border-t-transparent`}
      />
    </span>
  )
}
