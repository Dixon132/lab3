import React from 'react'
import { AlertTriangle, CheckCircle2 } from 'lucide-react'
import { apiFetch } from '../services/api'

export default function AlertasPage({ alertas, onAtendida }) {
  const atender = async (id) => {
    await apiFetch(`/api/v1/alertas/${id}/atender`, { method: 'PATCH' })
    onAtendida(id)
  }

  const pendientes = alertas.filter((a) => !a.atendida).length

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight text-white">Alertas ({pendientes} pendientes)</h2>
        <p className="text-xs text-neutral-400 mt-0.5">Placas no registradas y vehículos sin saldo</p>
      </div>
      <div className="grid gap-3">
        {alertas.length === 0 && (
          <div className="p-8 text-center bg-[#121212] border border-neutral-800 rounded-2xl text-neutral-500 text-sm">
            No hay alertas registradas.
          </div>
        )}
        {alertas.map((a) => (
          <div
            key={a.id}
            className={`p-4 rounded-2xl border flex flex-wrap items-center justify-between gap-4 ${
              a.atendida
                ? 'bg-[#121212]/60 border-neutral-800/80 opacity-60'
                : 'bg-[#121212] border-red-900/60'
            }`}
          >
            <div className="flex items-center gap-4">
              {a.imagen_url && (
                <img src={a.imagen_url} alt={a.placa} className="w-16 h-12 object-cover rounded-lg border border-neutral-700" />
              )}
              <div>
                <div className="flex items-center gap-2">
                  <AlertTriangle className={`w-4 h-4 ${a.atendida ? 'text-neutral-500' : 'text-red-400'}`} />
                  <span className="font-mono font-semibold text-white">{a.placa}</span>
                  <span className="text-[11px] px-2 py-0.5 rounded-full bg-red-950/70 text-red-300 border border-red-900/60 uppercase">
                    {a.tipo}
                  </span>
                </div>
                <p className="text-xs text-neutral-400 mt-1">
                  {a.caseta_nombre} · {a.categoria} · {a.created_at ? new Date(a.created_at).toLocaleString('es-BO') : ''}
                </p>
              </div>
            </div>
            {a.atendida ? (
              <span className="inline-flex items-center gap-1.5 text-xs text-emerald-400">
                <CheckCircle2 className="w-4 h-4" /> Atendida
              </span>
            ) : (
              <button
                onClick={() => atender(a.id)}
                className="px-3.5 py-1.5 rounded-xl bg-white hover:bg-neutral-200 text-black text-xs font-medium transition"
              >
                Marcar atendida
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
