import type { HealthResponse, ParamValues, ToolInfo, ToolResult } from '../types/api'

let authToken = ''

export function setToken(token: string) {
  authToken = token.trim()
}

function authHeaders(): HeadersInit {
  return authToken ? { Authorization: `Bearer ${authToken}` } : {}
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch('/api/health')
  if (!res.ok) throw new Error(`Health check failed (${res.status})`)
  return res.json()
}

export async function fetchTools(): Promise<ToolInfo[]> {
  const res = await fetch('/api/tools', { headers: authHeaders() })
  if (!res.ok) throw new Error(`Failed to load tools (${res.status})`)
  return res.json()
}

export async function runTool(
  tool: ToolInfo,
  params: ParamValues,
  file?: File | null,
): Promise<ToolResult> {
  const form = new FormData()
  if (file) form.append('file', file)
  form.append('params', JSON.stringify(params))

  const res = await fetch(`/api/tools/${encodeURIComponent(tool.name)}`, {
    method: 'POST',
    headers: authHeaders(),
    body: form,
  })
  if (!res.ok) {
    let detail = `Tool failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.detail) detail = String(body.detail)
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }

  const blob = await res.blob()
  const kind = res.headers.get('X-Output-Kind') || tool.produces
  const ext = res.headers.get('X-Output-Ext') || 'bin'
  const processMs = Number(res.headers.get('X-Process-Ms') || '0')
  let meta: Record<string, unknown> = {}
  try {
    meta = JSON.parse(res.headers.get('X-Output-Meta') || '{}')
  } catch {
    meta = {}
  }

  let textContent: string | undefined
  if (kind === 'json' || kind === 'markdown' || kind === 'subtitles') {
    textContent = await blob.text()
  }

  return {
    kind,
    ext,
    mime: blob.type,
    blob,
    url: URL.createObjectURL(blob),
    textContent,
    processMs,
    meta,
  }
}
