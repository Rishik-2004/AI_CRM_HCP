import { createSlice, createAsyncThunk } from '@reduxjs/toolkit'
import { sendChatMessage } from '../api/client.js'
import { setInteractionFromAI } from './interactionSlice.js'

export const sendMessage = createAsyncThunk(
  'chat/sendMessage',
  async ({ message, interactionId }, { dispatch, rejectWithValue }) => {
    dispatch(
      chatSlice.actions.pushMessage({ role: 'user', content: message })
    )
    try {
      const res = await sendChatMessage(message, interactionId)
      dispatch(setInteractionFromAI(res.interaction))
      dispatch(
        chatSlice.actions.pushMessage({
          role: 'assistant',
          content: res.reply,
          toolCalls: res.tool_calls,
        })
      )
      return res
    } catch (err) {
      dispatch(
        chatSlice.actions.pushMessage({
          role: 'assistant',
          content:
            "I couldn't reach the backend / AI service. Please check that the FastAPI server and your GROQ_API_KEY are configured, then try again.",
          isError: true,
        })
      )
      return rejectWithValue(err.message)
    }
  }
)

const chatSlice = createSlice({
  name: 'chat',
  initialState: {
    messages: [
      {
        role: 'assistant',
        content:
          'Log interaction details here (e.g., "Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure") or ask for help.',
      },
    ],
    isSending: false,
  },
  reducers: {
    pushMessage(state, action) {
      state.messages.push(action.payload)
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendMessage.pending, (state) => {
        state.isSending = true
      })
      .addCase(sendMessage.fulfilled, (state) => {
        state.isSending = false
      })
      .addCase(sendMessage.rejected, (state) => {
        state.isSending = false
      })
  },
})

export default chatSlice.reducer
