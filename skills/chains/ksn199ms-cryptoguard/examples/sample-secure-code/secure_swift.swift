// SYNTHETIC SECURE FIXTURE (Swift) — CryptoKit AES.GCM and SHA256.
import CryptoKit
import Foundation

func sealSecureSwift(data: Data, key: SymmetricKey) throws -> AES.GCM.SealedBox {
    return try AES.GCM.seal(data, using: key)
}

func hashSecureSwift(data: Data) -> SHA256.Digest {
    return SHA256.hash(data: data)
}
