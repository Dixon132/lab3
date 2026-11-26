/// Configuración central de la app móvil Flutter.
/// Reemplaza estos valores con tu URL pública de Render y tu Google Web Client ID.
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://lab3backend-ehd7.onrender.com',
  );

  /// IMPORTANTE: En Android, GoogleSignIn requiere el Web Client ID como `serverClientId`
  /// para emitir un `idToken` verificable por el backend.
  static const String googleServerClientId = String.fromEnvironment(
    'GOOGLE_SERVER_CLIENT_ID',
    defaultValue: '586320237275-v915r5pol6d16kemen5p2hit9e26afkd.apps.googleusercontent.com',
  );
}
