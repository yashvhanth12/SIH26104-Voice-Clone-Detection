import axios from 'axios'

// Configurable API base URL via Vite environment variables
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Accept': 'application/json',
  },
})

/**
 * Prepares audio file for backend inference.
 * Endpoint: POST /analyze
 * Payload: multipart/form-data with 'audio'
 */
export async function analyzeVoice(audioFile, options = {}) {
  const formData = new FormData()
  formData.append('audio', audioFile)

  return apiClient.post('/analyze', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    onUploadProgress: options.onUploadProgress,
  })
}

/**
 * Checks backend health and model readiness
 * Endpoint: GET /health
 */
export async function checkBackendHealth() {
  return apiClient.get('/health')
}

export default {
  analyzeVoice,
  checkBackendHealth,
  apiClient,
}
