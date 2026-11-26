import 'package:flutter_test/flutter_test.dart';
import 'package:peaje_ia_movil/main.dart';

void main() {
  testWidgets('PeajeApp smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const PeajeApp());
    expect(find.text('Control de Peaje'), findsOneWidget);
  });
}
