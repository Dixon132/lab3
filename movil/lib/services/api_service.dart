import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../config.dart';

class ApiService {
  static String? _token;
  static Map<String, dynamic>? _usuario;

  static Map<String, dynamic>? get usuario => _usuario;
  static bool get isLoggedIn => _token != null && _token!.isNotEmpty;

  static Future<void> loadSession() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString('peaje_token');
    final uStr = prefs.getString('peaje_user');
    if (uStr != null) _usuario = jsonDecode(uStr);
  }

  static Future<void> clearSession() async {
    _token = null;
    _usuario = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('peaje_token');
    await prefs.remove('peaje_user');
  }

  static Map<String, String> _authHeaders({bool json = true}) {
    final h = <String, String>{};
    if (_token != null) h['Authorization'] = 'Bearer $_token';
    if (json) h['Content-Type'] = 'application/json';
    return h;
  }

  /// Intercambia el Google ID Token por el JWT de sesión del sistema
  static Future<Map<String, dynamic>> loginGoogle(String idToken) async {
    final res = await http.post(
      Uri.parse('${AppConfig.apiBaseUrl}/api/v1/auth/google'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'id_token': idToken}),
    );
    final data = jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode != 200) {
      throw Exception(data['detail'] ?? 'Acceso denegado (${res.statusCode})');
    }
    _token = data['access_token'];
    _usuario = data['usuario'];
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('peaje_token', _token!);
    await prefs.setString('peaje_user', jsonEncode(_usuario));
    return _usuario!;
  }

  /// Modo Caseta: envía frame JPEG a POST /api/v1/pasos/frame
  static Future<Map<String, dynamic>> enviarFrameCaseta(Uint8List jpegBytes, {int casetaId = 1}) async {
    final req = http.MultipartRequest(
      'POST',
      Uri.parse('${AppConfig.apiBaseUrl}/api/v1/pasos/frame'),
    );
    req.headers.addAll(_authHeaders(json: false));
    req.fields['caseta_id'] = casetaId.toString();
    req.files.add(http.MultipartFile.fromBytes('file', jpegBytes, filename: 'frame.jpg'));

    final streamed = await req.send().timeout(const Duration(seconds: 35));
    final body = await streamed.stream.bytesToString();
    final data = jsonDecode(body);
    if (streamed.statusCode != 200) {
      throw Exception(data['detail'] ?? 'Error al procesar frame');
    }
    return data;
  }

  /// Modo Consulta: envía texto o imagen base64 al Agente Conversacional
  static Future<Map<String, dynamic>> consultarAgente({String mensaje = '', Uint8List? imagenBytes}) async {
    final payload = <String, dynamic>{'mensaje': mensaje};
    if (imagenBytes != null) {
      payload['imagen_b64'] = 'data:image/jpeg;base64,${base64Encode(imagenBytes)}';
    }
    final res = await http
        .post(
          Uri.parse('${AppConfig.apiBaseUrl}/api/v1/agente/chat'),
          headers: _authHeaders(),
          body: jsonEncode(payload),
        )
        .timeout(const Duration(seconds: 35));
    final data = jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode != 200) {
      throw Exception(data['detail'] ?? 'Error al consultar agente');
    }
    return data;
  }

  /// Resumen diario de caseta para Dashboard móvil
  static Future<Map<String, dynamic>> obtenerResumen({int casetaId = 0}) async {
    final res = await http.get(
      Uri.parse('${AppConfig.apiBaseUrl}/api/v1/casetas/$casetaId/resumen'),
      headers: _authHeaders(),
    );
    final data = jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode != 200) throw Exception(data['detail'] ?? 'Error al cargar resumen');
    return data;
  }
}
