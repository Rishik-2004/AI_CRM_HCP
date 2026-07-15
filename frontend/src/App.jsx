import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import Header from './components/Header.jsx'
import InteractionForm from './components/InteractionForm.jsx'
import AIAssistantPanel from './components/AIAssistantPanel.jsx'
import { initInteraction } from './store/interactionSlice.js'

export default function App() {
  const dispatch = useDispatch()
  const status = useSelector((state) => state.interaction.status)

  useEffect(() => {
    dispatch(initInteraction())
  }, [dispatch])

  return (
    <div className="app-shell">
      <Header />
      {status === 'loading' && <p>Starting a new interaction…</p>}
      <div className="split-layout">
        <InteractionForm />
        <AIAssistantPanel />
      </div>
    </div>
  )
}
