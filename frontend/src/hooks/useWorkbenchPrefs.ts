import { useEffect, useState } from 'react'
import type { EditorScheme, ShortcutMode } from '../types'

const VALID_EDITORS = new Set<EditorScheme>(['vscode', 'cursor', 'zed', 'windsurf', 'pycharm', 'webstorm'])

function readStorage<T extends string>(key: string, fallback: T, valid?: (v: string) => boolean): T {
  try {
    const val = localStorage.getItem(key)
    if (val && (!valid || valid(val))) return val as T
  } catch { /* ignore */ }
  return fallback
}

export function useWorkbenchPrefs() {
  const [theme, setTheme] = useState<'dark' | 'light'>(() =>
    readStorage('repo-guard-theme', 'dark', (v) => v === 'light' || v === 'dark')
  )
  const [shortcutMode, setShortcutMode] = useState<ShortcutMode>(() =>
    readStorage('repo-guard-shortcuts', 'enabled', (v) => v === 'enabled' || v === 'alt' || v === 'off')
  )
  const [editorScheme, setEditorScheme] = useState<EditorScheme>(() =>
    readStorage('repo-guard-editor', 'cursor', (v) => VALID_EDITORS.has(v as EditorScheme))
  )
  const [isWideDesktop, setIsWideDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.matchMedia('(min-width: 1120px)').matches : false
  )

  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1120px)')
    const onChange = () => setIsWideDesktop(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    document.documentElement.classList.toggle('light', theme === 'light')
    try { localStorage.setItem('repo-guard-theme', theme) } catch { /* ignore */ }
  }, [theme])

  useEffect(() => {
    try { localStorage.setItem('repo-guard-shortcuts', shortcutMode) } catch { /* ignore */ }
  }, [shortcutMode])

  useEffect(() => {
    try { localStorage.setItem('repo-guard-editor', editorScheme) } catch { /* ignore */ }
  }, [editorScheme])

  return {
    theme,
    setTheme,
    shortcutMode,
    setShortcutMode,
    editorScheme,
    setEditorScheme,
    isWideDesktop,
  }
}
