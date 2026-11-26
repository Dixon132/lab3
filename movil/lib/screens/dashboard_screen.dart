import 'package:flutter/material.dart';
import '../services/api_service.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  Map<String, dynamic>? _resumen;
  bool _loading = true;

  Future<void> _cargar() async {
    setState(() => _loading = true);
    try {
      final data = await ApiService.obtenerResumen(casetaId: 0);
      if (mounted) setState(() => _resumen = data);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator(color: Colors.white));
    final r = _resumen ?? {};
    final alertas = (r['alertas_pendientes'] ?? 0) as num;

    return RefreshIndicator(
      color: Colors.white,
      backgroundColor: const Color(0xFF141414),
      onRefresh: _cargar,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _card('Pasos registrados hoy', '${r['total_pasos'] ?? 0}', Icons.directions_car_outlined),
          _card('Recaudación del día', 'Bs. ${(r['recaudacion_bs'] ?? 0).toStringAsFixed(2)}', Icons.payments_outlined,
              valueColor: const Color(0xFF22C55E)),
          _card('Alertas pendientes', '$alertas', Icons.warning_amber_outlined,
              valueColor: alertas > 0 ? const Color(0xFFEF4444) : Colors.white),
          _card('Pasajeros detectados', '${r['total_pasajeros'] ?? 0}', Icons.people_outline),
          _card('Sin saldo / No registradas', '${r['sin_saldo'] ?? 0} / ${r['no_registradas'] ?? 0}', Icons.report_outlined,
              valueColor: const Color(0xFFF59E0B)),
        ],
      ),
    );
  }

  Widget _card(String title, String value, IconData icon, {Color valueColor = Colors.white}) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      decoration: BoxDecoration(
        color: const Color(0xFF141414),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFF262626)),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFF1E1E1E),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFF2C2C2C)),
            ),
            child: Icon(icon, color: const Color(0xFFD4D4D4), size: 20),
          ),
          const SizedBox(width: 14),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: const TextStyle(fontSize: 12, color: Color(0xFF8A8A8A))),
              const SizedBox(height: 3),
              Text(value, style: TextStyle(fontSize: 21, fontWeight: FontWeight.w700, color: valueColor)),
            ],
          ),
        ],
      ),
    );
  }
}
