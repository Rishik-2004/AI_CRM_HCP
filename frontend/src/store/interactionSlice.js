import { createSlice, createAsyncThunk } from '@reduxjs/toolkit'
import { createInteraction, getInteraction, finalizeInteraction } from '../api/client.js'

const emptyInteraction = {
  id: null,
  hcp_name: '',
  interaction_type: 'Meeting',
  date: '',
  time: '',
  attendees: [],
  topics_discussed: '',
  materials_shared: [],
  samples_distributed: [],
  sentiment: 'Neutral',
  outcomes: '',
  follow_up_actions: [],
  suggested_follow_ups: [],
  status: 'draft',
}

export const initInteraction = createAsyncThunk('interaction/init', async () => {
  return await createInteraction()
})

export const refreshInteraction = createAsyncThunk('interaction/refresh', async (id) => {
  return await getInteraction(id)
})

export const logInteraction = createAsyncThunk('interaction/finalize', async (id) => {
  return await finalizeInteraction(id)
})

const interactionSlice = createSlice({
  name: 'interaction',
  initialState: {
    data: emptyInteraction,
    lastUpdatedFields: [],
    status: 'idle', // idle | loading | ready
  },
  reducers: {
    // The ONLY place manual edits are allowed to flow through is this
    // reducer, and per the task spec the UI never dispatches it from the
    // form itself -- the left panel is read-only. It exists so the AI
    // assistant's tool responses can update the store.
    setInteractionFromAI(state, action) {
      const before = state.data
      const after = action.payload
      const changed = Object.keys(after).filter(
        (k) => JSON.stringify(before[k]) !== JSON.stringify(after[k])
      )
      state.data = { ...before, ...after }
      state.lastUpdatedFields = changed
    },
    clearHighlights(state) {
      state.lastUpdatedFields = []
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(initInteraction.pending, (state) => {
        state.status = 'loading'
      })
      .addCase(initInteraction.fulfilled, (state, action) => {
        state.data = action.payload
        state.status = 'ready'
      })
      .addCase(refreshInteraction.fulfilled, (state, action) => {
        state.data = action.payload
      })
      .addCase(logInteraction.fulfilled, (state, action) => {
        state.data = action.payload
      })
  },
})

export const { setInteractionFromAI, clearHighlights } = interactionSlice.actions
export default interactionSlice.reducer
