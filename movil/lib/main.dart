import 'package:flutter/material.dart';
import 'services/api_service.dart';
import 'screens/login_screen.dart';
import 'screens/home_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await ApiService.loadSession();
  runApp(const PeajeApp());
}

class PeajeApp extends StatefulWidget {
  const PeajeApp({super.key});

  @override
  State<PeajeApp> createState() => _PeajeAppState();
}

class _PeajeAppState extends State<PeajeApp> {
  bool _loggedIn = ApiService.isLoggedIn;

  @override
  Widget build(BuildContext context) {
    const bg = Color(0xFF0A0A0A);
    const surface = Color(0xFF141414);
    const border = Color(0xFF262626);

    return MaterialApp(
      title: 'Control de Peaje',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        scaffoldBackgroundColor: bg,
        colorScheme: const ColorScheme.dark(
          primary: Colors.white,
          onPrimary: Colors.black,
          secondary: Color(0xFFE5E5E5),
          onSecondary: Colors.black,
          surface: surface,
          onSurface: Color(0xFFF5F5F5),
          outline: border,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: bg,
          foregroundColor: Colors.white,
          elevation: 0,
          scrolledUnderElevation: 0,
          surfaceTintColor: Colors.transparent,
        ),
        cardTheme: CardThemeData(
          color: surface,
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
            side: const BorderSide(color: border),
          ),
        ),
        navigationBarTheme: NavigationBarThemeData(
          backgroundColor: const Color(0xFF0F0F0F),
          indicatorColor: Colors.white,
          surfaceTintColor: Colors.transparent,
          iconTheme: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return const IconThemeData(color: Colors.black);
            }
            return const IconThemeData(color: Color(0xFF8A8A8A));
          }),
          labelTextStyle: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600);
            }
            return const TextStyle(color: Color(0xFF8A8A8A), fontSize: 12);
          }),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            backgroundColor: Colors.white,
            foregroundColor: Colors.black,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            textStyle: const TextStyle(fontWeight: FontWeight.w600),
          ),
        ),
      ),
      home: _loggedIn
          ? HomeScreen(onLogout: () => setState(() => _loggedIn = false))
          : LoginScreen(onLoginSuccess: () => setState(() => _loggedIn = true)),
    );
  }
}
