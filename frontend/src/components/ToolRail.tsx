import type { ToolInfo } from '../types/api'

interface Props {
  tools: ToolInfo[]
  activeName: string | null
  onSelect: (name: string) => void
}

export function ToolRail({ tools, activeName, onSelect }: Props) {
  return (
    <aside className="tool-rail">
      <div className="rail-title">Tools ({tools.length})</div>
      <div className="rail-list">
        {tools.map((t) => (
          <button
            key={t.name}
            type="button"
            className={`rail-item ${t.name === activeName ? 'active' : ''}`}
            onClick={() => onSelect(t.name)}
          >
            <div className="rail-name">{t.label}</div>
            <div className="rail-badge">
              {t.accepts} → {t.produces}
            </div>
          </button>
        ))}
      </div>
    </aside>
  )
}
