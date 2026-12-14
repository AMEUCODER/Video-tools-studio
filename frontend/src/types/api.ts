export type ParamValue = string | number | boolean

export type ParamValues = Record<string, ParamValue>

export interface ParamSpec {
  name: string
  label: string
  kind: 'slider' | 'int' | 'choice' | 'bool' | 'text' | 'textarea' | string
  default: ParamValue
  min?: number | null
  max?: number | null
  step?: number | null
  choices: string[]
  help?: string
}

export interface ToolInfo {
  name: string
  label: string
  description: string
  params: ParamSpec[]
  accepts: 'video' | 'audio' | 'none' | string
  produces: 'video' | 'audio' | 'subtitles' | 'json' | 'markdown' | string
}

export interface HealthResponse {
  status: string
  tools: number
  max_upload_mb: number
  auth_required: boolean
}

export interface ToolResult {
  kind: string
  ext: string
  mime: string
  blob: Blob
  url: string
  textContent?: string
  processMs: number
  meta: Record<string, unknown>
}
