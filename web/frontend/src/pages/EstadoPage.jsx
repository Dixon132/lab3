import React, { useEffect, useState } from 'react'
import { Cpu, RefreshCw, CheckCircle2, XCircle } from 'lucide-react'
import { apiFetch } from '../services/api'

export default function EstadoPage() {
  const [estado, setEstado] = useState(null)
  const [loading, setLoading] = useState(false)

  const cargar = async () => {
    setLoading(true)
    try {
      const data = await apiFetch('/api/v1/estado')
      setEstado(data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { cargar() }, [])

  const online = estado?.inferencia?.online

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white">Estado del Servicio</h2>
          <p className="text-xs text-neutral-400 mt-0.5">Conectividad con el endpoint de inferencia en la nube</p>
        </div>
        <button
          onClick={cargar}
          disabled={loading}
          className="px-4 py-2 rounded-xl bg-white hover:bg-neutral-200 text-black text-xs font-medium flex items-center gap-2 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Verificar
        </button>
      </div>

      {estado && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-[#121212] border border-neutral-800 rounded-2xl p-6 space-y-3">
            <div className="flex items-center gap-3">
              {online ? (
                <CheckCircle2 className="w-6 h-6 text-emerald-400" />
              ) : (
                <XCircle className="w-6 h-6 text-red-400" />
              )}
              <div>
                <p className="font-semibold text-base text-white">
                  {online ? 'Inferencia Activa' : 'Inferencia Sin Respuesta'}
                </p>
                <p className="text-xs text-neutral-400 font-mono break-all">
                  {estado.inferencia.url || 'INFERENCE_URL no configurada'}
                </p>
              </div>
            </div>
            <div className="text-sm text-neutral-300 space-y-1.5 pt-3 border-t border-neutral-800">
              <p><span className="text-neutral-500">Latencia:</span> {estado.inferencia.latencia_ms ?? '—'} ms</p>
              <p><span className="text-neutral-500">GPU:</span> {estado.inferencia.detalle?.gpu || estado.inferencia.detalle?.dispositivo || '—'}</p>
              {estado.inferencia.error && <p className="text-red-400 text-xs pt-1">{estado.inferencia.error}</p>}
            </div>
          </div>

          <div className="bg-[#121212] border border-neutral-800 rounded-2xl p-6 space-y-2.5">
            <div className="flex items-center gap-2 text-white font-medium text-sm mb-2">
              <Cpu className="w-4 h-4 text-neutral-400" /> Modelos Activos
            </div>
            <ul className="text-sm text-neutral-300 space-y-1.5">
              <li><span className="text-neutral-500">M1 Placas + OCR:</span> {estado.inferencia.detalle?.modelos?.m1_placas_ocr || '—'}</li>
              <li><span className="text-neutral-500">M2 Segmentación:</span> {estado.inferencia.detalle?.modelos?.m2_segmentacion || '—'}</li>
              <li><span className="text-neutral-500">M3 Keypoints ruedas:</span> {estado.inferencia.detalle?.modelos?.m3_keypoints_ruedas || '—'}</li>
              <li><span className="text-neutral-500">M4 Pasajeros:</span> {estado.inferencia.detalle?.modelos?.m4_pasajeros || '—'}</li>
            </ul>
            <p className="text-xs text-neutral-500 pt-3 border-t border-neutral-800">
              Base de datos: {estado.bd_vehiculos} vehículos · {estado.bd_pasos} pasos registrados
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
