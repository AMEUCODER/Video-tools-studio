import type { Theme } from '../hooks/useTheme'
import { MoonIcon, RegistrationMark, SunIcon } from './Icons'

export type LinkState = 'connecting' | 'online' | 'offline'

interface Props {
  link: LinkState
  statusLabel: string
  theme: Theme
  onToggleTheme: () => void
}

export function Header({ link, statusLabel, theme, onToggleTheme }: Props) {
  return (
    <header className="header">
      <div className="brand">
        <RegistrationMark size={26} />
        <span className="brand__name">Video Tools Studio</span>
      </div>

      <div className="header__right">
        <div className={`status status--${link}`}>
          <span className="status__dot" aria-hidden="true" />
          {statusLabel}
        </div>
        <button
          type="button"
          className="icon-btn"
          onClick={onToggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
        >
          {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
        </button>
      </div>
    </header>
  )
}
