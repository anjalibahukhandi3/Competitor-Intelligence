'use client'

import { forwardRef, useState } from 'react'
import Field from './Field'

const InputField = forwardRef(function InputField(
  { label, type = 'text', error, hint, required = true, className, id, ...props },
  ref
) {
  const [showPassword, setShowPassword] = useState(false)
  const isPassword = type === 'password'

  return (
    <Field label={label} error={error} hint={hint} required={required} id={id} className={className}>
      {(control) => (
        <div className="relative">
          <input
            ref={ref}
            type={isPassword && showPassword ? 'text' : type}
            className={`field ${isPassword ? 'pr-16' : ''}`}
            {...control}
            {...props}
          />
          {isPassword && (
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute inset-y-0 right-0 px-3 text-sm font-medium text-muted hover:text-ink"
            >
              {showPassword ? 'Hide' : 'Show'}
            </button>
          )}
        </div>
      )}
    </Field>
  )
})

export default InputField
