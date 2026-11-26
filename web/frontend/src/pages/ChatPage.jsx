import React, { useRef, useState } from 'react'
import { Bot, Image as ImageIcon, Send, User } from 'lucide-react'
import { apiFetch } from '../services/api'

export default function ChatPage() {
  const [messages, setMessages] = useState([
    {
      role: 'bot',
      text: 'Escribe una placa (ej. 5267CRD) o sube una foto para consultar su estado en el sistema.',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const fileRef = useRef(null)

  const enviarTexto = async (e) => {
    e.preventDefault()
    if (!input.trim() || loading) return
    const txt = input.trim()
    setInput('')
    setMessages((m) => [...m, { role: 'user', text: txt }])
    setLoading(true)
    try {
      const res = await apiFetch('/api/v1/agente/chat', {
        method: 'POST',
        body: JSON.stringify({ mensaje: txt }),
      })
      setMessages((m) => [...m, { role: 'bot', text: res.respuesta, estado: res.estado, fuente: res.fuente, modelo: res.modelo_llm }])
    } catch (err) {
      setMessages((m) => [...m, { role: 'bot', text: `Error: ${err.message}` }])
    } finally {
      setLoading(false)
    }
  }

  const enviarImagen = async (e) => {
    const file = e.target.files?.[0]
    if (!file || loading) return
    const reader = new FileReader()
    reader.onload = async () => {
      const b64 = reader.result
      setMessages((m) => [...m, { role: 'user', text: `Imagen: ${file.name}`, img: b64 }])
      setLoading(true)
      try {
        const res = await apiFetch('/api/v1/agente/chat', {
          method: 'POST',
          body: JSON.stringify({ mensaje: 'Consultar placa de esta imagen', imagen_b64: b64 }),
        })
        setMessages((m) => [...m, { role: 'bot', text: res.respuesta, estado: res.estado, fuente: res.fuente, modelo: res.modelo_llm }])
      } catch (err) {
        setMessages((m) => [...m, { role: 'bot', text: `Error: ${err.message}` }])
      } finally {
        setLoading(false)
      }
    }
    reader.readAsDataURL(file)
    e.target.value = ''
  }

  return (
    <div className="flex flex-col h-[calc(100vh-5rem)] bg-[#121212] border border-neutral-800 rounded-2xl overflow-hidden">
      <div className="px-5 py-4 border-b border-neutral-800 flex items-center gap-3">
        <div className="p-2 rounded-lg bg-neutral-900 border border-neutral-800 text-neutral-200">
          <Bot className="w-4 h-4" />
        </div>
        <div>
          <h2 className="text-sm font-semibold text-white">Agente de Consulta</h2>
          <p className="text-xs text-neutral-400">Búsqueda de placas por texto o imagen</p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {m.role === 'bot' && (
              <div className="p-2 h-fit rounded-lg bg-neutral-900 border border-neutral-800 text-neutral-300">
                <Bot className="w-4 h-4" />
              </div>
            )}
            <div className={`max-w-xl rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
              m.role === 'user'
                ? 'bg-white text-black font-medium'
                : 'bg-[#1a1a1a] text-neutral-100 border border-neutral-800'
            }`}>
              {m.img && <img src={m.img} alt="Placa" className="w-48 rounded-lg mb-2 border border-neutral-300" />}
              {m.estado && (
                <span className="inline-block mb-1.5 px-2 py-0.5 text-[11px] font-semibold rounded bg-neutral-800 text-neutral-200 border border-neutral-700">
                  {m.estado}
                </span>
              )}
              <div>{m.text}</div>
              {m.fuente && (
                <div className="mt-2 text-[10.5px] text-neutral-500">
                  {m.fuente === 'llm' ? `Redactado por LLM (${m.modelo || 'qwen2.5'}) con datos de la BD` : 'Respuesta directa de la BD'}
                </div>
              )}
            </div>
            {m.role === 'user' && (
              <div className="p-2 h-fit rounded-lg bg-neutral-900 border border-neutral-800 text-neutral-300">
                <User className="w-4 h-4" />
              </div>
            )}
          </div>
        ))}
        {loading && <p className="text-xs text-neutral-400">Consultando...</p>}
      </div>

      <form onSubmit={enviarTexto} className="p-4 border-t border-neutral-800 flex items-center gap-2 bg-[#0e0e0e]">
        <input type="file" accept="image/*" ref={fileRef} onChange={enviarImagen} className="hidden" />
        <button
          type="button"
          onClick={() => fileRef.current?.click()}
          className="p-2.5 rounded-xl bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-200 transition"
          title="Subir foto de placa"
        >
          <ImageIcon className="w-4 h-4" />
        </button>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Escribe una placa (ej. 5267CRD, 1691-IER)..."
          className="flex-1 bg-[#141414] border border-neutral-800 rounded-xl px-4 py-2.5 text-sm text-white placeholder:text-neutral-500 outline-none focus:border-neutral-500"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2.5 rounded-xl bg-white hover:bg-neutral-200 text-black text-sm font-medium flex items-center gap-1.5 transition"
        >
          <Send className="w-4 h-4" /> Enviar
        </button>
      </form>
    </div>
  )
}
