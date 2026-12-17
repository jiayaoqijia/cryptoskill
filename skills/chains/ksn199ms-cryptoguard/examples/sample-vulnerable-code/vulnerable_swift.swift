// SYNTHETIC VULNERABLE FIXTURE (Swift) — DO NOT USE IN PRODUCTION.
import CommonCrypto
import CryptoKit
import Foundation

let API_KEY = "synthetic-swift-api-key-value"

func legacyCommonCryptoOptions() -> Int {
    return kCCOptionECBMode
}

func weakCryptoKitHash(data: Data) -> String {
    return Insecure.MD5.hash(data: data).description
}

func fixedNonce(data: Data, key: SymmetricKey) throws -> AES.GCM.SealedBox {
    let nonce = try AES.GCM.Nonce(data: Data([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]))
    return try AES.GCM.seal(data, using: key, nonce: nonce)
}
