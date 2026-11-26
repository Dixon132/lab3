import React, { useState } from 'react'
import { Eye, X } from 'lucide-react'

const BADGE_ESTADO = {
  aprobado: 'bg-emerald-950/70 text-emerald-300 border-emerald-800/60',
  sin_saldo: 'bg-amber-950/70 text-amber-300 border-amber-800/60',
  no_registrada: 'bg-red-950/70 text-red-300 border-red-800/60',
}

export default function PasosPage({ pasos }) {
  const [selected, setSelected] = useState(null)

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight text-white">Historial de Pasos ({pasos.length})</h2>
        <p className="text-xs text-neutral-400 mt-0.5">Registro histórico con evidencia visual</p>
      </div>
      <div className="bg-[#121212] border border-neutral-800 rounded-2xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-[#0e0e0e] text-neutral-400 text-[11px] uppercase tracking-wider">
            <tr>
              <th className="px-4 py-3">Evidencia</th>
              <th className="px-4 py-3">Placa</th>
              <th className="px-4 py-3">OCR</th>
              <th className="px-4 py-3">Categoría / Ejes</th>
              <th className="px-4 py-3">Pasajeros</th>
              <th className="px-4 py-3">Caseta</th>
              <th className="px-4 py-3">Monto</th>
              <th className="px-4 py-3">Estado</th>
              <th className="px-4 py-3">Fecha</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-800/80">
            {pasos.map((p) => (
              <tr key={p.id} className="hover:bg-neutral-900/60">
                <td className="px-4 py-2.5">
                  {p.imagen_url ? (
                    <button onClick={() => setSelected(p)} className="flex items-center gap-1.5 text-neutral-300 hover:text-white text-xs">
                      <img src={p.imagen_url} alt="" className="w-14 h-10 object-cover rounded border border-neutral-700" />
                      <Eye className="w-3.5 h-3.5" />
                    </button>
                  ) : <span className="text-neutral-600">—</span>}
                </td>
                <td className="px-4 py-2.5 font-mono font-semibold text-white">{p.placa_normalizada}</td>
                <td className="px-4 py-2.5 text-xs text-neutral-400">{(Number(p.confianza_ocr) * 100).toFixed(0)}%</td>
                <td className="px-4 py-2.5 capitalize text-neutral-200">{p.categoria_detectada} ({p.ejes_detectados} ejes)</td>
                <td className="px-4 py-2.5 text-neutral-300">{p.pasajeros ?? 0}</td>
                <td className="px-4 py-2.5 text-xs text-neutral-300">{p.caseta_nombre}</td>
                <td className="px-4 py-2.5 font-medium text-white">Bs. {Number(p.monto).toFixed(2)}</td>
                <td className="px-4 py-2.5">
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${BADGE_ESTADO[p.estado] || 'bg-neutral-800 text-neutral-300 border-neutral-700'}`}>
                    {p.estado}
                  </span>
                </td>
                <td className="px-4 py-2.5 text-xs text-neutral-400">
                  {p.created_at ? new Date(p.created_at).toLocaleString('es-BO') : '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="fixed inset-0 bg-black/85 z-50 flex items-center justify-center p-4" onClick={() => setSelected(null)}>
          <div className="bg-[#121212] border border-neutral-800 rounded-2xl max-w-3xl w-full p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-3">
              <span className="font-mono text-sm font-semibold text-white">{selected.placa_normalizada} · {selected.caseta_nombre}</span>
              <button onClick={() => setSelected(null)} className="text-neutral-400 hover:text-white"><X className="w-5 h-5" /></button>
            </div>
            <img src={selected.imagen_url} alt="Evidencia" className="w-full max-h-[75vh] object-contain rounded-xl bg-black" />
          </div>
        </div>
      )}
    </div>
  )
}
