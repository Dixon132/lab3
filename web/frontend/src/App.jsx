import React, { useEffect, useState } from 'react'
import { Activity, AlertTriangle, Bot, Car, Cpu, History, LogOut } from 'lucide-react'
import { API_URL, apiFetch, clearSession, getStoredUser, getToken } from './services/api'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import VehiculosPage from './pages/VehiculosPage'
import PasosPage from './pages/PasosPage'
import AlertasPage from './pages/AlertasPage'
import ChatPage from './pages/ChatPage'
import EstadoPage from './pages/EstadoPage'

const NAV = [
  { id: 'panel', label: 'Panel en vivo', icon: Activity },
  { id: 'vehiculos', label: 'Vehículos', icon: Car },
  { id: 'pasos', label: 'Pasos', icon: History },
  { id: 'alertas', label: 'Alertas', icon: AlertTriangle },
  { id: 'chat', label: 'Agente', icon: Bot },
  { id: 'estado', label: 'Estado', icon: Cpu },
]

export default function App() {
  const [usuario, setUsuario] = useState(getStoredUser())
  const [tab, setTab] = useState('panel')
  const [pasos, setPasos] = useState([])
  const [alertas, setAlertas] = useState([])
  const [resumen, setResumen] = useState({ total_pasos: 0, recaudacion_bs: 0, total_pasajeros: 0 })
  const [sseConnected, setSseConnected] = useState(false)

  const cargarDatos = async () => {
    try {
      const [p, a, r] = await Promise.all([
        apiFetch('/api/v1/pasos?limit=50'),
        apiFetch('/api/v1/alertas'),
        apiFetch('/api/v1/casetas/0/resumen'),
      ])
      setPasos(p)
      setAlertas(a)
      setResumen(r)
    } catch (err) {
      if (String(err.message).includes('401') || String(err.message).includes('Sesión')) {
        clearSession()
        setUsuario(null)
      }
    }
  }

  useEffect(() => {
    if (!usuario) return
    cargarDatos()

    const token = getToken()
    const es = new EventSource(`${API_URL}/api/v1/stream?token=${encodeURIComponent(token)}`)
    es.addEventListener('connected', () => setSseConnected(true))
    es.addEventListener('nuevo_paso', (ev) => {
      const paso = JSON.parse(ev.data)
      setPasos((prev) => [paso, ...prev.slice(0, 99)])
      setResumen((prev) => ({
        ...prev,
        total_pasos: (prev.total_pasos || 0) + 1,
        recaudacion_bs: Number(prev.recaudacion_bs || 0) + (paso.estado === 'aprobado' ? Number(paso.monto || 0) : 0),
        total_pasajeros: (prev.total_pasajeros || 0) + Number(paso.pasajeros || 0),
      }))
    })
    es.addEventListener('nueva_alerta', (ev) => {
      const alerta = JSON.parse(ev.data)
      setAlertas((prev) => [alerta, ...prev])
    })
    es.addEventListener('alerta_atendida', (ev) => {
      const updated = JSON.parse(ev.data)
      setAlertas((prev) => prev.map((x) => (x.id === updated.id ? { ...x, atendida: true } : x)))
    })
    es.onerror = () => setSseConnected(false)

    return () => es.close()
  }, [usuario])

  if (!usuario) {
    return <LoginPage onLogin={(u) => setUsuario(u)} />
  }

  const alertasPendientes = alertas.filter((a) => !a.atendida).length

  return (
    <div className="min-h-screen flex bg-[#0a0a0a] text-neutral-100">
      {/* Sidebar minimalista mate */}
      <aside className="w-60 bg-[#0f0f0f] border-r border-neutral-800/90 flex flex-col justify-between p-4 shrink-0">
        <div>
          <div className="px-2 py-3 mb-5 border-b border-neutral-800/90 flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-white text-black font-bold text-xs flex items-center justify-center">
              CP
            </div>
            <div>
              <h1 className="font-semibold text-sm text-white leading-tight">Control de Peaje</h1>
              <p className="text-[11px] text-neutral-500">La Paz · Bolivia</p>
            </div>
          </div>
          <nav className="space-y-1">
            {NAV.map((item) => {
              const Icon = item.icon
              const active = tab === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm font-medium transition ${
                    active ? 'bg-white text-black' : 'text-neutral-400 hover:text-white hover:bg-neutral-900'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.id === 'alertas' && alertasPendientes > 0 && (
                    <span className={`px-1.5 py-0.5 text-[11px] font-semibold rounded-full ${
                      active ? 'bg-black text-white' : 'bg-red-600 text-white'
                    }`}>
                      {alertasPendientes}
                    </span>
                  )}
                </button>
              )
            })}
          </nav>
        </div>

        <div className="pt-4 border-t border-neutral-800/90 space-y-2.5">
          <div className="px-2">
            <p className="text-xs font-medium text-white truncate">{usuario.nombre}</p>
            <p className="text-[11px] text-neutral-500 truncate">{usuario.email_google}</p>
            <span className="inline-block mt-1.5 px-2 py-0.5 text-[10px] uppercase tracking-wider rounded bg-neutral-900 text-neutral-300 border border-neutral-800">
              {usuario.rol}
            </span>
          </div>
          <button
            onClick={() => { clearSession(); setUsuario(null) }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition"
          >
            <LogOut className="w-3.5 h-3.5" /> Cerrar sesión
          </button>
        </div>
      </aside>

      {/* Contenido */}
      <main className="flex-1 p-6 md:p-8 overflow-y-auto">
        {tab === 'panel' && <DashboardPage pasos={pasos} alertas={alertas} resumen={resumen} sseConnected={sseConnected} />}
        {tab === 'vehiculos' && <VehiculosPage usuario={usuario} />}
        {tab === 'pasos' && <PasosPage pasos={pasos} />}
        {tab === 'alertas' && (
          <AlertasPage
            alertas={alertas}
            onAtendida={(id) => setAlertas((prev) => prev.map((a) => (a.id === id ? { ...a, atendida: true } : a)))}
          />
        )}
        {tab === 'chat' && <ChatPage />}
        {tab === 'estado' && <EstadoPage />}
      </main>
    </div>
  )
}
