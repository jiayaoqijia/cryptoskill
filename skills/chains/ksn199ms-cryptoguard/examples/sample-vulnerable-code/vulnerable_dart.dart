// SYNTHETIC VULNERABLE FIXTURE (Dart) — DO NOT USE IN PRODUCTION.
import 'dart:io';
import 'package:encrypt/encrypt.dart';

const DB_PASSWORD = 'synthetic-dart-db-password';

Encrypted encryptDartEcb(Key key, String text) {
  final encrypter = Encrypter(AES(key, mode: AESMode.ecb));
  final iv = IV.fromLength(16);
  return encrypter.encrypt(text, iv: iv);
}

HttpClient insecureDartClient() {
  final client = HttpClient();
  client.badCertificateCallback = (X509Certificate cert, String host, int port) => true;
  return client;
}

dynamic unverifiedJwt(String token) {
  return JWT.decode(token);
}
