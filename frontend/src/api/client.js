const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

async function handle(res) {
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    throw new Error(`API error ${res.status}: ${text}`)
  }
  return res.json()
}

export async function createInteraction() {
  const res = await fetch(`${API_BASE}/interactions/new`, { method: 'POST' })
  return handle(res)
}

export async function getInteraction(id) {
  const res = await fetch(`${API_BASE}/interactions/${id}`)
  return handle(res)
}

export async function sendChatMessage(message, interactionId) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, interaction_id: interactionId }),
  })
  return handle(res)
}

export async function finalizeInteraction(id) {
  const res = await fetch(`${API_BASE}/interactions/${id}/finalize`, { method: 'POST' })
  return handle(res)
}
