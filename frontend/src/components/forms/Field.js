import { useId } from 'react'

/**
 * Label, control and error message.
 * children receives the props that tie the control to its label and error.
 */
export default function Field({ label, error, hint, required = false, id, className = '', children }) {
  const generatedId = useId()
  const controlId = id || generatedId
  const noteId = `${controlId}-note`

  return (
    <div className={className}>
      <label htmlFor={controlId} className="mb-1.5 block text-sm font-medium">
        {label}
        {!required && <span className="font-normal text-muted"> (optional)</span>}
      </label>
      {children({
        id: controlId,
        'aria-invalid': Boolean(error),
        'aria-describedby': error || hint ? noteId : undefined,
      })}
      {(error || hint) && (
        <p id={noteId} className={`mt-1.5 text-sm ${error ? 'text-danger' : 'text-muted'}`}>
          {error || hint}
        </p>
      )}
    </div>
  )
}
