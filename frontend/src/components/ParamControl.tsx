import type { ParamSpec, ParamValue } from '../types/api'

interface Props {
  spec: ParamSpec
  value: ParamValue
  onChange: (val: ParamValue) => void
}

export function ParamControl({ spec, value, onChange }: Props) {
  if (spec.kind === 'bool') {
    return (
      <label className="param-row param-check">
        <span>{spec.label}</span>
        <input
          type="checkbox"
          checked={Boolean(value)}
          onChange={(e) => onChange(e.target.checked)}
        />
      </label>
    )
  }

  if (spec.kind === 'choice') {
    return (
      <label className="param-col">
        <span>{spec.label}</span>
        <select value={String(value)} onChange={(e) => onChange(e.target.value)}>
          {spec.choices.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </label>
    )
  }

  if (spec.kind === 'slider' || spec.kind === 'int') {
    const num = Number(value)
    return (
      <label className="param-col">
        <div className="param-head">
          <span>{spec.label}</span>
          <code>{num}</code>
        </div>
        <input
          type="range"
          min={spec.min ?? 0}
          max={spec.max ?? 100}
          step={spec.kind === 'int' ? 1 : (spec.step ?? 0.1)}
          value={num}
          onChange={(e) => onChange(Number(e.target.value))}
        />
      </label>
    )
  }

  if (spec.kind === 'textarea') {
    return (
      <label className="param-col">
        <span>{spec.label}</span>
        <textarea
          rows={4}
          value={String(value)}
          onChange={(e) => onChange(e.target.value)}
        />
      </label>
    )
  }

  return (
    <label className="param-col">
      <span>{spec.label}</span>
      <input
        type="text"
        value={String(value)}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  )
}
