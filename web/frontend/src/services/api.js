export const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
export const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || ''

export function getToken() {
  return localStorage.getItem('peaje_token') || ''
}

export function setSession(token, usuario) {
  localStorage.setItem('peaje_token', token)
  localStorage.setItem('peaje_user', JSON.stringify(usuario))
}

export function clearSession() {
  localStorage.removeItem('peaje_token')
  localStorage.removeItem('peaje_user')
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem('peaje_user') || 'null')
  } catch {
    return null
  }
}

export async function apiFetch(path, options = {}) {
  const token = getToken()
  const headers = { ...(options.headers || {}) }
  if (token) headers.Authorization = `Bearer ${token}`
  if (!(options.body instanceof FormData) && options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  const res = await fetch(`${API_URL}${path}`, { ...options, headers })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || `Error HTTP ${res.status}`)
  }
  return data
}
