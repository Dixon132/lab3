import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import '../services/api_service.dart';

class CasetaScreen extends StatefulWidget {
  const CasetaScreen({super.key});

  @override
  State<CasetaScreen> createState() => _CasetaScreenState();
}

class _CasetaScreenState extends State<CasetaScreen> {
  CameraController? _controller;
  bool _ready = false;
  bool _autoCapture = false;
  bool _sending = false;
  Timer? _timer;
  int _casetaId = 1;
  Map<String, dynamic>? _ultimoResultado;
  String? _statusMsg;

  @override
  void initState() {
    super.initState();
    _initCamera();
  }

  Future<void> _initCamera() async {
    try {
      final cams = await availableCameras();
      if (cams.isEmpty) {
        setState(() => _statusMsg = 'No se encontró cámara disponible.');
        return;
      }
      _controller = CameraController(cams.first, ResolutionPreset.medium, enableAudio: false);
      await _controller!.initialize();
      if (mounted) setState(() => _ready = true);
    } catch (e) {
      setState(() => _statusMsg = 'Error de cámara: $e');
    }
  }

  Future<void> _capturarYEnviar() async {
    if (!_ready || _controller == null || _sending) return;
    setState(() {
      _sending = true;
      _statusMsg = null;
    });
    try {
      final file = await _controller!.takePicture();
      final bytes = await file.readAsBytes();
      final resp = await ApiService.enviarFrameCaseta(bytes, casetaId: _casetaId);
      if (mounted) {
        setState(() {
          // En modo video la mayoría de frames no traen placa nueva: se conserva la última tarjeta
          if (resp['paso'] != null) _ultimoResultado = resp;
          _statusMsg = resp['registrado'] == true
              ? null
              : (resp['motivo'] ?? 'Sin placa detectada en este frame');
        });
      }
    } catch (e) {
      if (mounted) setState(() => _statusMsg = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  void _toggleAuto() {
    setState(() => _autoCapture = !_autoCapture);
    _timer?.cancel();
    if (_autoCapture) {
      _timer = Timer.periodic(const Duration(milliseconds: 500), (_) {
        if (!_sending) _capturarYEnviar();
      });
    }
  }

  Widget _buildEvidenceImage(String url, {BoxFit fit = BoxFit.cover}) {
    if (url.startsWith('data:image')) {
      final comma = url.indexOf(',');
      if (comma != -1) {
        try {
          final Uint8List bytes = base64Decode(url.substring(comma + 1));
          return Image.memory(bytes, fit: fit);
        } catch (_) {}
      }
    }
    return Image.network(
      url,
      fit: fit,
      errorBuilder: (_, __, ___) => const Center(
        child: Icon(Icons.broken_image_outlined, color: Color(0xFF666666)),
      ),
    );
  }

  void _abrirEvidenciaCompleta(Map<String, dynamic> paso) {
    final imgUrl = (paso['imagen_url'] ?? '').toString();
    if (imgUrl.isEmpty) return;
    showDialog(
      context: context,
      builder: (_) => Dialog(
        backgroundColor: const Color(0xFF121212),
        insetPadding: const EdgeInsets.all(14),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: Color(0xFF2B2B2B)),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 8, 8),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      '${paso['placa_normalizada']} · ${paso['categoria_detectada']} · ${paso['ejes_detectados']} ejes · ${paso['pasajeros'] ?? 0} pax',
                      style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close, size: 20),
                    onPressed: () => Navigator.pop(context),
                  ),
                ],
              ),
            ),
            Flexible(
              child: InteractiveViewer(
                minScale: 0.8,
                maxScale: 4.0,
                child: ClipRRect(
                  borderRadius: const BorderRadius.vertical(bottom: Radius.circular(16)),
                  child: _buildEvidenceImage(imgUrl, fit: BoxFit.contain),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    _timer?.cancel();
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final paso = _ultimoResultado?['paso'] as Map<String, dynamic>?;
    final estado = paso?['estado'] as String?;
    final imgUrl = (paso?['imagen_url'] ?? '').toString();

    final Color colorEstado = estado == 'aprobado'
        ? const Color(0xFF22C55E)
        : estado == 'sin_saldo'
            ? const Color(0xFFF59E0B)
            : const Color(0xFFEF4444);

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          child: Row(
            children: [
              const Text('Caseta:', style: TextStyle(fontSize: 13, color: Color(0xFFA3A3A3))),
              const SizedBox(width: 8),
              DropdownButton<int>(
                value: _casetaId,
                dropdownColor: const Color(0xFF141414),
                underline: const SizedBox.shrink(),
                style: const TextStyle(color: Colors.white, fontSize: 13.5, fontWeight: FontWeight.w500),
                items: const [
                  DropdownMenuItem(value: 1, child: Text('Caseta 01 - Autopista LP')),
                  DropdownMenuItem(value: 2, child: Text('Caseta 02 - El Alto Sur')),
                  DropdownMenuItem(value: 3, child: Text('Caseta 03 - Viacha')),
                ],
                onChanged: (v) => setState(() => _casetaId = v ?? 1),
              ),
              const Spacer(),
              if (_sending)
                const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                ),
            ],
          ),
        ),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: Container(
                color: const Color(0xFF121212),
                child: _ready && _controller != null
                    ? CameraPreview(_controller!)
                    : Center(
                        child: Text(
                          _statusMsg ?? 'Iniciando cámara...',
                          style: const TextStyle(color: Color(0xFF8A8A8A), fontSize: 13),
                        ),
                      ),
              ),
            ),
          ),
        ),
        if (paso != null)
          Container(
            width: double.infinity,
            margin: const EdgeInsets.fromLTRB(12, 10, 12, 6),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFF141414),
              border: Border.all(color: colorEstado.withValues(alpha: 0.7)),
              borderRadius: BorderRadius.circular(14),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (imgUrl.isNotEmpty)
                  GestureDetector(
                    onTap: () => _abrirEvidenciaCompleta(paso),
                    child: Stack(
                      children: [
                        ClipRRect(
                          borderRadius: BorderRadius.circular(10),
                          child: SizedBox(
                            width: 108,
                            height: 82,
                            child: _buildEvidenceImage(imgUrl),
                          ),
                        ),
                        Positioned(
                          right: 4,
                          bottom: 4,
                          child: Container(
                            padding: const EdgeInsets.all(3),
                            decoration: BoxDecoration(
                              color: Colors.black.withValues(alpha: 0.7),
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: const Icon(Icons.zoom_in, size: 14, color: Colors.white),
                          ),
                        ),
                      ],
                    ),
                  ),
                if (imgUrl.isNotEmpty) const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            '${paso['placa_normalizada']}',
                            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, fontFamily: 'monospace'),
                          ),
                          const Spacer(),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: colorEstado.withValues(alpha: 0.16),
                              border: Border.all(color: colorEstado.withValues(alpha: 0.6)),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Text(
                              (estado ?? '').toUpperCase(),
                              style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: colorEstado),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        '${paso['categoria_detectada']} · ${paso['ejes_detectados']} ejes · ${paso['pasajeros'] ?? 0} pax',
                        style: const TextStyle(fontSize: 12.5, color: Color(0xFFD4D4D4)),
                      ),
                      const SizedBox(height: 3),
                      Text(
                        'Tarifa: Bs. ${_ultimoResultado?['tarifa_aplicable'] ?? paso['monto']} · ${_ultimoResultado?['latencia_ms'] ?? '-'} ms',
                        style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: Colors.white),
                      ),
                      if (_ultimoResultado?['saldo_restante'] != null)
                        Text(
                          'Saldo restante: Bs. ${_ultimoResultado?['saldo_restante']}',
                          style: const TextStyle(fontSize: 11.5, color: Color(0xFFA3A3A3)),
                        ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        if (_statusMsg != null)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            child: Text(_statusMsg!, style: const TextStyle(color: Color(0xFFF59E0B), fontSize: 12.5)),
          ),
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 6, 12, 12),
          child: Row(
            children: [
              Expanded(
                child: SizedBox(
                  height: 46,
                  child: FilledButton.icon(
                    onPressed: _sending ? null : _capturarYEnviar,
                    icon: const Icon(Icons.camera_alt_outlined, size: 18),
                    label: const Text('Capturar'),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: SizedBox(
                  height: 46,
                  child: OutlinedButton.icon(
                    onPressed: _toggleAuto,
                    style: OutlinedButton.styleFrom(
                      foregroundColor: _autoCapture ? const Color(0xFFEF4444) : Colors.white,
                      side: BorderSide(
                        color: _autoCapture ? const Color(0xFFEF4444) : const Color(0xFF333333),
                      ),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    icon: Icon(_autoCapture ? Icons.stop : Icons.play_arrow, size: 18),
                    label: Text(_autoCapture ? 'Detener 2 FPS' : 'Video 2 FPS'),
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
