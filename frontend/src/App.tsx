import { useEffect, useMemo, useRef, useState } from 'react'
import { Header, type LinkState } from './components/Header'
import { Inspector } from './components/Inspector'
import { Stage } from './components/Stage'
import { ToolRail } from './components/ToolRail'
import { useTheme } from './hooks/useTheme'
import { fetchHealth, fetchTools, runTool } from './services/api'
import type { ParamValue, ParamValues, ToolInfo, ToolResult } from './types/api'

function defaultsFor(tool: ToolInfo): ParamValues {
  const out: ParamValues = {}
  for (const p of tool.params) out[p.name] = p.default
  return out
}

export function App() {
  const { theme, toggle } = useTheme()
  const [tools, setTools] = useState<ToolInfo[]>([])
  const [activeName, setActiveName] = useState<string | null>(null)
  const [valuesByTool, setValuesByTool] = useState<Record<string, ParamValues>>({})
  const [inputFile, setInputFile] = useState<File | null>(null)
  const [inputUrl, setInputUrl] = useState<string | null>(null)
  const [result, setResult] = useState<ToolResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [link, setLink] = useState<LinkState>('connecting')
  const [statusLabel, setStatusLabel] = useState('Connecting')
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setLink('online')
        setStatusLabel(`Connected · ${h.tools} tools`)
      })
      .catch(() => {
        setLink('offline')
        setStatusLabel('Server offline')
      })
    fetchTools()
      .then((list) => {
        setTools(list)
        if (list.length > 0) setActiveName((prev) => prev ?? list[0].name)
      })
      .catch((err) => setError(String(err)))
  }, [])

  const tool = useMemo(
    () => tools.find((t) => t.name === activeName) ?? tools[0],
    [tools, activeName],
  )
  const values = tool ? (valuesByTool[tool.name] ?? defaultsFor(tool)) : {}

  const onFileSelected = (file: File | undefined) => {
    if (!file) return
    if (inputUrl) URL.revokeObjectURL(inputUrl)
    setInputFile(file)
    setInputUrl(URL.createObjectURL(file))
    setResult(null)
    setError(null)
  }

  const onChangeParam = (name: string, val: ParamValue) => {
    if (!tool) return
    setValuesByTool((prev) => ({
      ...prev,
      [tool.name]: { ...(prev[tool.name] ?? defaultsFor(tool)), [name]: val },
    }))
  }

  const onApply = async () => {
    if (!tool || busy) return
    setBusy(true)
    setError(null)
    try {
      const res = await runTool(tool, values, inputFile)
      setResult((prev) => {
        if (prev?.url) URL.revokeObjectURL(prev.url)
        return res
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  const onDownload = () => {
    if (!result || !tool) return
    const a = document.createElement('a')
    a.href = result.url
    a.download = `${tool.name}.${result.ext}`
    a.click()
  }

  return (
    <div className="app">
      <Header link={link} statusLabel={statusLabel} theme={theme} onToggleTheme={toggle} />

      <div className="workbench">
        <ToolRail
          tools={tools}
          activeName={tool?.name ?? null}
          onSelect={(name) => {
            setActiveName(name)
            setError(null)
          }}
        />
        <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0, minHeight: 0 }}>
          {error && <div className="error-banner">{error}</div>}
          <Stage
            tool={tool}
            inputFile={inputFile}
            inputUrl={inputUrl}
            result={result}
            busy={busy}
            onPickFile={() => fileRef.current?.click()}
          />
        </div>
        <Inspector
          tool={tool}
          values={values}
          busy={busy}
          result={result}
          onChange={onChangeParam}
          onReset={() => tool && setValuesByTool((p) => ({ ...p, [tool.name]: defaultsFor(tool) }))}
          onApply={onApply}
          onDownload={onDownload}
        />
      </div>

      <input
        ref={fileRef}
        type="file"
        accept="video/*,audio/*,image/*"
        hidden
        onChange={(e) => onFileSelected(e.target.files?.[0])}
      />
    </div>
  )
}
