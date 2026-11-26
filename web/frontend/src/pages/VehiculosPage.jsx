import React, { useEffect, useState } from 'react'
import { Plus, Trash2, Search, Edit2 } from 'lucide-react'
import { apiFetch } from '../services/api'

const CATEGORIAS = ['moto', 'auto', 'minibus', 'camion', 'bus']

export default function VehiculosPage({ usuario }) {
  const [vehiculos, setVehiculos] = useState([])
  const [q, setQ] = useState('')
  const [form, setForm] = useState({ placa: '', propietario: '', categoria: 'auto', ejes: 2, saldo: 50 })
  const [editingId, setEditingId] = useState(null)
  const [msg, setMsg] = useState('')
  const isAdmin = usuario?.rol === 'admin'

  const cargar = async (busq = '') => {
    const data = await apiFetch(`/api/v1/vehiculos?q=${encodeURIComponent(busq)}`)
    setVehiculos(data)
  }

  useEffect(() => { cargar() }, [])

  const guardar = async (e) => {
    e.preventDefault()
    setMsg('')
    try {
      if (editingId) {
        await apiFetch(`/api/v1/vehiculos/${editingId}`, {
          method: 'PUT',
          body: JSON.stringify({
            propietario: form.propietario,
            categoria: form.categoria,
            ejes: Number(form.ejes),
            saldo: Number(form.saldo),
          }),
        })
        setEditingId(null)
      } else {
        await apiFetch('/api/v1/vehiculos', {
          method: 'POST',
          body: JSON.stringify({ ...form, ejes: Number(form.ejes), saldo: Number(form.saldo) }),
        })
      }
      setForm({ placa: '', propietario: '', categoria: 'auto', ejes: 2, saldo: 50 })
      cargar(q)
    } catch (err) {
      setMsg(err.message)
    }
  }

  const eliminar = async (id) => {
    if (!confirm('¿Eliminar este vehículo?')) return
    await apiFetch(`/api/v1/vehiculos/${id}`, { method: 'DELETE' })
    cargar(q)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white">Vehículos ({vehiculos.length})</h2>
          <p className="text-xs text-neutral-400 mt-0.5">Padrón de placas autorizadas y saldos</p>
        </div>
        <div className="flex items-center gap-2 bg-[#121212] border border-neutral-800 rounded-xl px-3 py-2">
          <Search className="w-4 h-4 text-neutral-500" />
          <input
            value={q}
            onChange={(e) => { setQ(e.target.value); cargar(e.target.value) }}
            placeholder="Buscar placa o propietario..."
            className="bg-transparent text-sm outline-none text-white placeholder:text-neutral-500 w-56"
          />
        </div>
      </div>

      {isAdmin && (
        <form onSubmit={guardar} className="bg-[#121212] border border-neutral-800 rounded-2xl p-4 grid grid-cols-1 md:grid-cols-6 gap-3">
          <input
            required
            disabled={!!editingId}
            value={form.placa}
            onChange={(e) => setForm({ ...form, placa: e.target.value.toUpperCase() })}
            placeholder="Placa (ej. 5267CRD)"
            className="bg-[#0a0a0a] border border-neutral-800 rounded-xl px-3 py-2 text-sm font-mono uppercase text-white placeholder:text-neutral-500 focus:border-neutral-500 outline-none"
          />
          <input
            required
            value={form.propietario}
            onChange={(e) => setForm({ ...form, propietario: e.target.value })}
            placeholder="Propietario"
            className="bg-[#0a0a0a] border border-neutral-800 rounded-xl px-3 py-2 text-sm text-white placeholder:text-neutral-500 md:col-span-2 focus:border-neutral-500 outline-none"
          />
          <select
            value={form.categoria}
            onChange={(e) => setForm({ ...form, categoria: e.target.value })}
            className="bg-[#0a0a0a] border border-neutral-800 rounded-xl px-3 py-2 text-sm text-white outline-none"
          >
            {CATEGORIAS.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <div className="flex gap-2">
            <input
              type="number" min={2} max={10}
              value={form.ejes}
              onChange={(e) => setForm({ ...form, ejes: e.target.value })}
              placeholder="Ejes"
              className="bg-[#0a0a0a] border border-neutral-800 rounded-xl px-2 py-2 text-sm text-white w-16 outline-none"
            />
            <input
              type="number" step="0.5" min={0}
              value={form.saldo}
              onChange={(e) => setForm({ ...form, saldo: e.target.value })}
              placeholder="Saldo"
              className="bg-[#0a0a0a] border border-neutral-800 rounded-xl px-2 py-2 text-sm text-white w-full outline-none"
            />
          </div>
          <button type="submit" className="bg-white hover:bg-neutral-200 text-black rounded-xl px-4 py-2 text-sm font-medium flex items-center justify-center gap-1.5 transition">
            <Plus className="w-4 h-4" /> {editingId ? 'Actualizar' : 'Agregar'}
          </button>
          {msg && <p className="md:col-span-6 text-xs text-red-400">{msg}</p>}
        </form>
      )}

      <div className="bg-[#121212] border border-neutral-800 rounded-2xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-[#0e0e0e] text-neutral-400 text-[11px] uppercase tracking-wider">
            <tr>
              <th className="px-4 py-3">Placa</th>
              <th className="px-4 py-3">Propietario</th>
              <th className="px-4 py-3">Categoría</th>
              <th className="px-4 py-3">Ejes</th>
              <th className="px-4 py-3">Saldo (Bs.)</th>
              {isAdmin && <th className="px-4 py-3 text-right">Acciones</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-800/80">
            {vehiculos.map((v) => (
              <tr key={v.id} className="hover:bg-neutral-900/60">
                <td className="px-4 py-3 font-mono font-semibold text-white">{v.placa}</td>
                <td className="px-4 py-3 text-neutral-200">{v.propietario}</td>
                <td className="px-4 py-3 capitalize text-neutral-300">{v.categoria}</td>
                <td className="px-4 py-3 text-neutral-300">{v.ejes}</td>
                <td className={`px-4 py-3 font-medium ${Number(v.saldo) <= 0 ? 'text-red-400' : 'text-emerald-400'}`}>
                  Bs. {Number(v.saldo).toFixed(2)}
                </td>
                {isAdmin && (
                  <td className="px-4 py-3 text-right space-x-3">
                    <button
                      onClick={() => {
                        setEditingId(v.id)
                        setForm({ placa: v.placa, propietario: v.propietario, categoria: v.categoria, ejes: v.ejes, saldo: v.saldo })
                      }}
                      className="text-neutral-400 hover:text-white transition"
                    >
                      <Edit2 className="w-4 h-4 inline" />
                    </button>
                    <button onClick={() => eliminar(v.id)} className="text-neutral-500 hover:text-red-400 transition">
                      <Trash2 className="w-4 h-4 inline" />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
