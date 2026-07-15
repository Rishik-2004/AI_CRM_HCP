import { useSelector, useDispatch } from 'react-redux'
import { useEffect } from 'react'
import { clearHighlights, logInteraction } from '../store/interactionSlice.js'

function Field({ label, value, placeholder, fieldKey, highlighted }) {
  const isEmpty = !value || (Array.isArray(value) && value.length === 0)
  return (
    <div className="field-group">
      <label>{label}</label>
      {Array.isArray(value) ? (
        <div className={`readonly-field ${isEmpty ? 'placeholder' : ''} ${highlighted ? 'highlight' : ''}`}>
          {isEmpty ? (
            placeholder
          ) : (
            <div className="chip-list">
              {value.map((v, i) => (
                <span className="chip" key={i}>{v}</span>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className={`readonly-field ${isEmpty ? 'placeholder' : ''} ${highlighted ? 'highlight' : ''}`}>
          {isEmpty ? placeholder : value}
        </div>
      )}
    </div>
  )
}

export default function InteractionForm() {
  const dispatch = useDispatch()
  const { data, lastUpdatedFields } = useSelector((state) => state.interaction)

  useEffect(() => {
    if (lastUpdatedFields.length === 0) return
    const t = setTimeout(() => dispatch(clearHighlights()), 1800)
    return () => clearTimeout(t)
  }, [lastUpdatedFields, dispatch])

  const isHi = (key) => lastUpdatedFields.includes(key)

  return (
    <div className="panel">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div className="panel-title">Interaction Details</div>
        <span className="status-badge">{data.status}</span>
      </div>

      <Field label="HCP Name" value={data.hcp_name} placeholder="Search or select HCP…" highlighted={isHi('hcp_name')} />

      <Field
        label="Interaction Type"
        value={data.interaction_type}
        placeholder="Meeting"
        highlighted={isHi('interaction_type')}
      />

      <div className="field-row">
        <Field label="Date" value={data.date} placeholder="—" highlighted={isHi('date')} />
        <Field label="Time" value={data.time} placeholder="—" highlighted={isHi('time')} />
      </div>

      <Field label="Attendees" value={data.attendees} placeholder="Enter names or search…" highlighted={isHi('attendees')} />

      <Field
        label="Topics Discussed"
        value={data.topics_discussed}
        placeholder="Enter key discussion points…"
        highlighted={isHi('topics_discussed')}
      />

      <Field
        label="Materials Shared"
        value={data.materials_shared}
        placeholder="No materials added."
        highlighted={isHi('materials_shared')}
      />

      <Field
        label="Samples Distributed"
        value={data.samples_distributed}
        placeholder="No samples added."
        highlighted={isHi('samples_distributed')}
      />

      <div className="field-group">
        <label>Observed / Inferred HCP Sentiment</label>
        <div className="sentiment-row">
          {['Positive', 'Neutral', 'Negative'].map((s) => (
            <span
              key={s}
              className={`sentiment-option ${data.sentiment === s ? `active-${s.toLowerCase()}` : ''}`}
            >
              {s}
            </span>
          ))}
        </div>
      </div>

      <Field label="Outcomes" value={data.outcomes} placeholder="Key outcomes or agreements…" highlighted={isHi('outcomes')} />

      <Field
        label="Follow-up Actions"
        value={data.follow_up_actions}
        placeholder="Enter next steps or tasks…"
        highlighted={isHi('follow_up_actions')}
      />

      {data.suggested_follow_ups?.length > 0 && (
        <div className="field-group">
          <label>AI Suggested Follow-ups</label>
          <ul className="suggested-followups">
            {data.suggested_follow_ups.map((s, i) => (
              <li key={i}>→ {s}</li>
            ))}
          </ul>
        </div>
      )}

      <button
        className="finalize-btn"
        disabled={!data.id || data.status === 'logged'}
        onClick={() => dispatch(logInteraction(data.id))}
      >
        {data.status === 'logged' ? 'Interaction Logged ✓' : 'Finalize & Log Interaction'}
      </button>
    </div>
  )
}
