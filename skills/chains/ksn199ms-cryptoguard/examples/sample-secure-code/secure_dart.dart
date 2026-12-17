// SYNTHETIC SECURE FIXTURE (Dart) — Safe AES-GCM and random IV.
import 'package:encrypt/encrypt.dart';

Encrypted encryptDartGcm(Key key, String text) {
  final encrypter = Encrypter(AES(key, mode: AESMode.gcm));
  final iv = IV.fromSecureRandom(12);
  return encrypter.encrypt(text, iv: iv);
}
