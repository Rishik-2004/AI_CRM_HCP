import { configureStore } from '@reduxjs/toolkit'
import interactionReducer from './interactionSlice.js'
import chatReducer from './chatSlice.js'

export const store = configureStore({
  reducer: {
    interaction: interactionReducer,
    chat: chatReducer,
  },
})
