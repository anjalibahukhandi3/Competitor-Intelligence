/** An on/off switch. The label is read out but not shown, so put a visible one beside it. */
export default function Switch({ checked, onChange, label, disabled = false }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-7 w-12 shrink-0 rounded-full border transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
        checked ? 'border-key bg-key' : 'border-edge bg-panel'
      }`}
    >
      <span
        aria-hidden="true"
        className={`absolute left-[3px] top-[3px] h-5 w-5 rounded-full transition-transform ${
          checked ? 'translate-x-5 bg-on-key' : 'bg-edge'
        }`}
      />
    </button>
  )
}
