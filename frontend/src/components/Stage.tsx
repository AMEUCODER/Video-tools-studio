import type { ToolInfo, ToolResult } from '../types/api'

interface Props {
  tool: ToolInfo | undefined
  inputFile: File | null
  inputUrl: string | null
  result: ToolResult | null
  busy: boolean
  onPickFile: () => void
}

export function Stage({ tool, inputFile, inputUrl, result, busy, onPickFile }: Props) {
  return (
    <main className="stage">
      <div className="stage-bar">
        <span>
          {inputFile ? `Input: ${inputFile.name}` : tool?.accepts === 'none' ? 'No input file required' : 'Drop or open a video/audio file'}
        </span>
        <button type="button" className="btn" onClick={onPickFile}>
          Open Media
        </button>
      </div>

      <div className="stage-canvas">
        {busy && <div className="busy-banner">Processing with FFmpeg / OpenCV / AI...</div>}

        {result ? (
          result.kind === 'video' ? (
            <video key={result.url} src={result.url} controls className="media-preview" />
          ) : result.kind === 'audio' ? (
            <div className="audio-card">
              <audio key={result.url} src={result.url} controls />
              <pre className="meta-box">{JSON.stringify(result.meta, null, 2)}</pre>
            </div>
          ) : (
            <pre className="text-output">{result.textContent ?? ''}</pre>
          )
        ) : inputUrl ? (
          inputFile?.type.startsWith('audio/') ? (
            <audio src={inputUrl} controls />
          ) : inputFile?.type.startsWith('image/') ? (
            <img src={inputUrl} alt="Reference input" className="media-preview" />
          ) : (
            <video src={inputUrl} controls className="media-preview" />
          )
        ) : (
          <div className="empty-stage">
            <h2>{tool?.label ?? 'Video Tools Studio'}</h2>
            <p>{tool?.description ?? 'Select a tool on the left to get started.'}</p>
          </div>
        )}
      </div>
    </main>
  )
}
