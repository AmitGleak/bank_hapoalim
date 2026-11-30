import { useCallback, useEffect, useRef, useState } from 'react'

export function useDebounced<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delayMs)
    return () => clearTimeout(t)
  }, [value, delayMs])
  return debounced
}

/**
 * A boolean that is true for `ms` after `trigger()` is called. Used to keep polling
 * briefly after an action whose effect arrives asynchronously (via Kafka).
 */
export function useWatchWindow(ms = 8000): [boolean, () => void] {
  const [active, setActive] = useState(false)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const trigger = useCallback(() => {
    setActive(true)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setActive(false), ms)
  }, [ms])
  useEffect(() => () => clearTimeout(timer.current), [])
  return [active, trigger]
}
