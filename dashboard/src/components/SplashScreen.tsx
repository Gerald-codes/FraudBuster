import { useEffect, useState } from 'react'

const MIN_VISIBLE_MS = 900
const FADE_MS = 420

interface SplashScreenProps {
  /** True once the app has enough data to show. The splash still waits out MIN_VISIBLE_MS. */
  ready: boolean
  onFinished: () => void
}

export function SplashScreen({ ready, onFinished }: SplashScreenProps) {
  const [canClose, setCanClose] = useState(false)
  const closing = ready && canClose

  useEffect(() => {
    const timer = setTimeout(() => setCanClose(true), MIN_VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [])

  useEffect(() => {
    if (!closing) return
    const timer = setTimeout(onFinished, FADE_MS)
    return () => clearTimeout(timer)
  }, [closing, onFinished])

  return (
    <div className={`splash${closing ? ' is-closing' : ''}`} aria-hidden="true">
      <div className="splash-mark">
        <span className="splash-word">FraudBuster</span>
        <span className="splash-bar">
          <span className="splash-fill" />
        </span>
        <span className="splash-note">Inspecting reviews&hellip;</span>
      </div>
    </div>
  )
}
