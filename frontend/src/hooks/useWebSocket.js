import { useEffect, useRef, useState, useCallback } from 'react'

/**
 * Live panel updates over WebSocket (§25, §35, §48), with automatic
 * reconnect. Falls back gracefully -- pages using this hook should still
 * work from their initial REST fetch if the socket never connects.
 */
export default function usePanelWebSocket(energyDnaId) {
  const [lastMessage, setLastMessage] = useState(null)
  const [connected, setConnected] = useState(false)
  const wsRef = useRef(null)
  const reconnectTimer = useRef(null)
  const closedByUs = useRef(false)

  const connect = useCallback(() => {
    if (!energyDnaId) return
    const base = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'
    const ws = new WebSocket(`${base}/ws/panels/${energyDnaId}`)

    ws.onopen = () => setConnected(true)
    ws.onmessage = (event) => {
      try {
        setLastMessage(JSON.parse(event.data))
      } catch {
        /* ignore malformed frames */
      }
    }
    ws.onclose = () => {
      setConnected(false)
      if (!closedByUs.current) {
        reconnectTimer.current = setTimeout(connect, 3000)
      }
    }
    ws.onerror = () => ws.close()

    wsRef.current = ws
  }, [energyDnaId])

  useEffect(() => {
    closedByUs.current = false
    connect()
    return () => {
      closedByUs.current = true
      clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
    }
  }, [connect])

  return { lastMessage, connected }
}
