import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../services/api_service.dart';

class ConsultaScreen extends StatefulWidget {
  const ConsultaScreen({super.key});

  @override
  State<ConsultaScreen> createState() => _ConsultaScreenState();
}

class _ConsultaScreenState extends State<ConsultaScreen> {
  final _ctrl = TextEditingController();
  final _picker = ImagePicker();
  bool _loading = false;
  final List<Map<String, dynamic>> _msgs = [
    {
      'role': 'bot',
      'text': 'Escribe una placa (ej. 5267CRD) o envía una foto para consultar su estado en el sistema.',
    }
  ];

  Future<void> _enviar({Uint8List? imgBytes, String? customText}) async {
    final texto = (customText ?? _ctrl.text).trim();
    if (texto.isEmpty && imgBytes == null) return;
    _ctrl.clear();
    setState(() {
      _msgs.add({'role': 'user', 'text': imgBytes != null ? 'Foto de placa enviada' : texto, 'img': imgBytes});
      _loading = true;
    });
    try {
      final res = await ApiService.consultarAgente(mensaje: texto, imagenBytes: imgBytes);
      setState(() {
        _msgs.add({'role': 'bot', 'text': res['respuesta'] ?? 'Sin respuesta', 'estado': res['estado']});
      });
    } catch (e) {
      setState(() => _msgs.add({'role': 'bot', 'text': 'Error: $e'}));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _tomarFoto(ImageSource src) async {
    final xfile = await _picker.pickImage(source: src, imageQuality: 80, maxWidth: 1280);
    if (xfile == null) return;
    final bytes = await xfile.readAsBytes();
    await _enviar(imgBytes: bytes, customText: 'Consultar placa de esta imagen');
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.all(14),
            itemCount: _msgs.length,
            itemBuilder: (_, i) {
              final m = _msgs[i];
              final isUser = m['role'] == 'user';
              return Align(
                alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  margin: const EdgeInsets.symmetric(vertical: 5),
                  padding: const EdgeInsets.all(13),
                  constraints: const BoxConstraints(maxWidth: 320),
                  decoration: BoxDecoration(
                    color: isUser ? Colors.white : const Color(0xFF141414),
                    border: isUser ? null : Border.all(color: const Color(0xFF262626)),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (m['img'] != null)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(8),
                            child: Image.memory(m['img'], height: 120, fit: BoxFit.cover),
                          ),
                        ),
                      if (m['estado'] != null)
                        Container(
                          margin: const EdgeInsets.only(bottom: 6),
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: const Color(0xFF222222),
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            m['estado'].toString().toUpperCase(),
                            style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: Colors.white),
                          ),
                        ),
                      Text(
                        m['text'] ?? '',
                        style: TextStyle(
                          color: isUser ? Colors.black : const Color(0xFFE5E5E5),
                          fontSize: 13.5,
                          height: 1.4,
                        ),
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
        ),
        if (_loading) const LinearProgressIndicator(color: Colors.white, backgroundColor: Color(0xFF1F1F1F)),
        Container(
          padding: const EdgeInsets.all(10),
          decoration: const BoxDecoration(
            color: Color(0xFF0F0F0F),
            border: Border(top: BorderSide(color: Color(0xFF222222))),
          ),
          child: Row(
            children: [
              IconButton(
                tooltip: 'Foto cámara',
                icon: const Icon(Icons.camera_alt_outlined, color: Color(0xFFD4D4D4)),
                onPressed: _loading ? null : () => _tomarFoto(ImageSource.camera),
              ),
              IconButton(
                tooltip: 'Foto galería',
                icon: const Icon(Icons.photo_library_outlined, color: Color(0xFFD4D4D4)),
                onPressed: _loading ? null : () => _tomarFoto(ImageSource.gallery),
              ),
              Expanded(
                child: TextField(
                  controller: _ctrl,
                  textCapitalization: TextCapitalization.characters,
                  style: const TextStyle(color: Colors.white, fontSize: 14),
                  decoration: InputDecoration(
                    hintText: 'Placa (ej. 5267CRD)...',
                    hintStyle: const TextStyle(color: Color(0xFF737373)),
                    filled: true,
                    fillColor: const Color(0xFF141414),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                      borderSide: const BorderSide(color: Color(0xFF262626)),
                    ),
                    enabledBorder: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                      borderSide: const BorderSide(color: Color(0xFF262626)),
                    ),
                    focusedBorder: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                      borderSide: const BorderSide(color: Colors.white),
                    ),
                  ),
                  onSubmitted: (_) => _enviar(),
                ),
              ),
              const SizedBox(width: 8),
              IconButton(
                style: IconButton.styleFrom(
                  backgroundColor: Colors.white,
                  foregroundColor: Colors.black,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
                icon: const Icon(Icons.send, size: 18),
                onPressed: _loading ? null : () => _enviar(),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
