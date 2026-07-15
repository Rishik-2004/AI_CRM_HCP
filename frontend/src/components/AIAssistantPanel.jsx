import { useState, useRef, useEffect } from 'react'
import { useSelector, useDispatch } from 'react-redux'
import { sendMessage } from '../store/chatSlice.js'

export default function AIAssistantPanel() {
  const dispatch = useDispatch()
  const { messages, isSending } = useSelector((state) => state.chat)
  const interactionId = useSelector((state) => state.interaction.data.id)
  const [input, setInput] = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = () => {
    const trimmed = input.trim()
    if (!trimmed || isSending) return
    dispatch(sendMessage({ message: trimmed, interactionId }))
    setInput('')
  }

  return (
    <div className="panel ai-panel">
      <div className="ai-panel-header">
        <span>🤖</span>
        <span className="panel-title" style={{ marginBottom: 0 }}>AI Assistant</span>
      </div>
      <div className="ai-panel-subtitle">Log interaction via chat</div>

      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} className={`chat-bubble ${m.role} ${m.isError ? 'error' : ''}`}>
            {m.content}
            {m.toolCalls?.length > 0 && (
              <div className="tool-tag-row">
                {m.toolCalls.map((t, j) => (
                  <span className="tool-tag" key={j}>⚙ {t}</span>
                ))}
              </div>
            )}
          </div>
        ))}
        {isSending && <div className="chat-bubble assistant">Thinking…</div>}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input-row">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSend()}
          placeholder='Describe interaction… e.g. "Met Dr. Smith, discussed Product X, positive sentiment, shared brochure"'
          disabled={isSending}
        />
        <button onClick={handleSend} disabled={isSending}>
          Log
        </button>
      </div>
    </div>
  )
}
