import type { BaseWallet } from "solana-agent-kit";
import { PublicKey, type Transaction, type VersionedTransaction } from "@solana/web3.js";

/**
 * SolanaAgentKit always needs a wallet. The Viper402 safety check is a read-only HTTP
 * call and never signs or sends anything, so this example uses a wallet that holds no
 * private key and refuses every signing request. Replace it with KeypairWallet (or your
 * own signer) once you want the agent to execute the trades this check approves.
 */
export class ReadOnlyWallet implements BaseWallet {
  readonly publicKey = PublicKey.default; // 11111111111111111111111111111111

  async signTransaction<T extends Transaction | VersionedTransaction>(_tx: T): Promise<T> {
    throw new Error("ReadOnlyWallet cannot sign transactions (no private key).");
  }

  async signAllTransactions<T extends Transaction | VersionedTransaction>(_txs: T[]): Promise<T[]> {
    throw new Error("ReadOnlyWallet cannot sign transactions (no private key).");
  }

  async signAndSendTransaction<T extends Transaction | VersionedTransaction>(_tx: T): Promise<{ signature: string }> {
    throw new Error("ReadOnlyWallet cannot sign or send transactions (no private key).");
  }

  async signMessage(_message: Uint8Array): Promise<Uint8Array> {
    throw new Error("ReadOnlyWallet cannot sign messages (no private key).");
  }
}
