import React, { useEffect, useRef, useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { apiFetch, GOOGLE_CLIENT_ID, setSession } from '../services/api'

export default function LoginPage({ onLogin }) {
  const btnRef = useRef(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const init = () => {
      if (!window.google || !btnRef.current || !GOOGLE_CLIENT_ID) return
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: async (response) => {
          setError('')
          setLoading(true)
          try {
            const data = await apiFetch('/api/v1/auth/google', {
              method: 'POST',
              body: JSON.stringify({ id_token: response.credential }),
            })
            setSession(data.access_token, data.usuario)
            onLogin(data.usuario)
          } catch (err) {
            setError(err.message || 'Acceso denegado')
          } finally {
            setLoading(false)
          }
        },
      })
      window.google.accounts.id.renderButton(btnRef.current, {
        theme: 'outline',
        size: 'large',
        width: 310,
        shape: 'rectangular',
        text: 'signin_with',
        locale: 'es',
      })
    }

    const timer = setInterval(() => {
      if (window.google) {
        clearInterval(timer)
        init()
      }
    }, 200)
    return () => clearInterval(timer)
  }, [onLogin])

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0a0a0a] p-4">
      <div className="w-full max-w-sm bg-[#121212] border border-neutral-800 rounded-2xl p-8">
        <div className="mb-8">
          <div className="w-9 h-9 rounded-lg bg-white text-black font-bold flex items-center justify-center text-sm tracking-tight mb-5">
            CP
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-white">Control de Peaje</h1>
          <p className="text-sm text-neutral-400 mt-1.5">
            Inicia sesión con una cuenta de Google autorizada.
          </p>
        </div>

        {!GOOGLE_CLIENT_ID && (
          <div className="mb-4 p-3 rounded-lg bg-amber-950/40 border border-amber-800/50 text-amber-300 text-xs">
            Configura <code>VITE_GOOGLE_CLIENT_ID</code> en Vercel.
          </div>
        )}

        <div className="flex justify-center py-2">
          <div ref={btnRef} />
        </div>

        {loading && (
          <p className="text-center text-xs text-neutral-400 mt-4">Verificando acceso...</p>
        )}

        {error && (
          <div className="mt-5 p-3.5 rounded-xl bg-red-950/40 border border-red-900/60 flex items-start gap-2.5 text-red-200 text-xs">
            <ShieldAlert className="w-4 h-4 shrink-0 text-red-400 mt-0.5" />
            <div>
              <p className="font-medium text-red-300">Acceso denegado</p>
              <p className="mt-0.5 text-red-200/80">{error}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
