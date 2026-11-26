import React, { useState } from 'react'
import { Activity, AlertTriangle, Banknote, Car, Users, Eye, X } from 'lucide-react'

const BADGE_ESTADO = {
  aprobado: 'bg-emerald-950/70 text-emerald-300 border-emerald-800/60',
  sin_saldo: 'bg-amber-950/70 text-amber-300 border-amber-800/60',
  no_registrada: 'bg-red-950/70 text-red-300 border-red-800/60',
}

export default function DashboardPage({ pasos, alertas, resumen, sseConnected }) {
  const [imgModal, setImgModal] = useState(null)
  const alertasActivas = alertas.filter((a) => !a.atendida)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white">Panel en Tiempo Real</h2>
          <p className="text-xs text-neutral-400 mt-0.5">Monitoreo en vivo de pasos, recaudación y alertas</p>
        </div>
        <span className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border ${
          sseConnected
            ? 'bg-emerald-950/50 text-emerald-300 border-emerald-800/60'
            : 'bg-amber-950/50 text-amber-300 border-amber-800/60'
        }`}>
          <span className={`w-2 h-2 rounded-full ${sseConnected ? 'bg-emerald-400' : 'bg-amber-400'}`} />
          {sseConnected ? 'Conectado en vivo' : 'Reconectando...'}
        </span>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard icon={<Car className="w-4 h-4" />} label="Pasos hoy" value={resumen.total_pasos} />
        <KpiCard icon={<Banknote className="w-4 h-4" />} label="Recaudación hoy" value={`Bs. ${Number(resumen.recaudacion_bs || 0).toFixed(2)}`} />
        <KpiCard icon={<AlertTriangle className="w-4 h-4" />} label="Alertas activas" value={alertasActivas.length} alert={alertasActivas.length > 0} />
        <KpiCard icon={<Users className="w-4 h-4" />} label="Pasajeros detectados" value={resumen.total_pasajeros || 0} />
      </div>

      {/* Banner última alerta */}
      {alertasActivas.length > 0 && (
        <div className="p-3.5 rounded-xl bg-red-950/30 border border-red-900/60 flex items-center gap-3">
          <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
          <div className="text-xs text-red-200">
            <strong className="uppercase">{alertasActivas[0].tipo}:</strong> Placa{' '}
            <code className="px-1.5 py-0.5 rounded bg-black/50 text-white font-mono">{alertasActivas[0].placa}</code> en{' '}
            {alertasActivas[0].caseta_nombre}.
          </div>
        </div>
      )}

      {/* Tabla en vivo */}
      <div className="bg-[#121212] border border-neutral-800 rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-neutral-800 flex items-center gap-2">
          <Activity className="w-4 h-4 text-neutral-400" />
          <h3 className="text-sm font-medium text-white">Últimos vehículos registrados</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#0e0e0e] text-neutral-400 text-[11px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Evidencia</th>
                <th className="px-4 py-3">Placa</th>
                <th className="px-4 py-3">Categoría</th>
                <th className="px-4 py-3">Ejes</th>
                <th className="px-4 py-3">Pasajeros</th>
                <th className="px-4 py-3">Monto</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Hora</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-800/80">
              {pasos.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-neutral-500 text-xs">
                    Aún no se registraron vehículos. Envía un frame desde la app móvil en Modo Caseta.
                  </td>
                </tr>
              ) : (
                pasos.slice(0, 15).map((p) => (
                  <tr key={p.id} className="hover:bg-neutral-900/60 transition">
                    <td className="px-4 py-2.5">
                      {p.imagen_url ? (
                        <button onClick={() => setImgModal(p)} className="relative group block">
                          <img src={p.imagen_url} alt={p.placa_normalizada} className="w-16 h-11 object-cover rounded-lg border border-neutral-700" />
                          <span className="absolute inset-0 bg-black/55 opacity-0 group-hover:opacity-100 rounded-lg flex items-center justify-center transition">
                            <Eye className="w-4 h-4 text-white" />
                          </span>
                        </button>
                      ) : (
                        <span className="text-xs text-neutral-600">—</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-white">{p.placa_normalizada}</td>
                    <td className="px-4 py-2.5 capitalize text-neutral-200">{p.categoria_detectada}</td>
                    <td className="px-4 py-2.5 text-neutral-300">{p.ejes_detectados}</td>
                    <td className="px-4 py-2.5 text-neutral-300">{p.pasajeros ?? 0}</td>
                    <td className="px-4 py-2.5 font-medium text-white">Bs. {Number(p.monto).toFixed(2)}</td>
                    <td className="px-4 py-2.5">
                      <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${BADGE_ESTADO[p.estado] || 'bg-neutral-800 text-neutral-300 border-neutral-700'}`}>
                        {p.estado}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-xs text-neutral-400">
                      {p.created_at ? new Date(p.created_at).toLocaleTimeString('es-BO') : '-'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {imgModal && (
        <div className="fixed inset-0 bg-black/85 z-50 flex items-center justify-center p-4" onClick={() => setImgModal(null)}>
          <div className="bg-[#121212] border border-neutral-800 rounded-2xl max-w-3xl w-full p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-3">
              <span className="font-mono text-sm font-semibold text-white">
                {imgModal.placa_normalizada} · {imgModal.categoria_detectada} · {imgModal.ejes_detectados} ejes · {imgModal.pasajeros ?? 0} pax
              </span>
              <button onClick={() => setImgModal(null)} className="text-neutral-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <img src={imgModal.imagen_url} alt="Evidencia" className="w-full max-h-[75vh] object-contain rounded-xl bg-black" />
          </div>
        </div>
      )}
    </div>
  )
}

function KpiCard({ icon, label, value, alert = false }) {
  return (
    <div className={`bg-[#121212] border rounded-2xl p-5 flex items-center justify-between ${
      alert ? 'border-red-900/70' : 'border-neutral-800'
    }`}>
      <div>
        <p className="text-xs text-neutral-400">{label}</p>
        <p className={`text-2xl font-semibold tracking-tight mt-1 ${alert ? 'text-red-400' : 'text-white'}`}>{value}</p>
      </div>
      <div className={`p-2.5 rounded-xl border ${
        alert ? 'bg-red-950/40 text-red-400 border-red-900/50' : 'bg-neutral-900 text-neutral-300 border-neutral-800'
      }`}>
        {icon}
      </div>
    </div>
  )
}
