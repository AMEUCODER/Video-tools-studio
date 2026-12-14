import { ParamControl } from './ParamControl'
import type { ParamValue, ParamValues, ToolInfo, ToolResult } from '../types/api'

interface Props {
  tool: ToolInfo | undefined
  values: ParamValues
  busy: boolean
  result: ToolResult | null
  onChange: (name: string, val: ParamValue) => void
  onReset: () => void
  onApply: () => void
  onDownload: () => void
}

export function Inspector({
  tool,
  values,
  busy,
  result,
  onChange,
  onReset,
  onApply,
  onDownload,
}: Props) {
  if (!tool) return <aside className="inspector" />

  return (
    <aside className="inspector">
      <div className="inspector-head">
        <h3>{tool.label}</h3>
        <p>{tool.description}</p>
      </div>

      <div className="inspector-params">
        {tool.params.map((spec) => (
          <ParamControl
            key={spec.name}
            spec={spec}
            value={values[spec.name] ?? spec.default}
            onChange={(val) => onChange(spec.name, val)}
          />
        ))}
      </div>

      <div className="inspector-actions">
        <button type="button" className="btn btn--primary btn--wide" disabled={busy} onClick={onApply}>
          {busy ? 'Running...' : 'Run Tool'}
        </button>
        <div className="action-row">
          <button type="button" className="btn" onClick={onReset}>
            Reset
          </button>
          <button type="button" className="btn" disabled={!result} onClick={onDownload}>
            Download {result ? `.${result.ext}` : ''}
          </button>
        </div>
        {result && (
          <div className="status-note">
            Done in {result.processMs} ms ({result.kind})
          </div>
        )}
      </div>
    </aside>
  )
}
