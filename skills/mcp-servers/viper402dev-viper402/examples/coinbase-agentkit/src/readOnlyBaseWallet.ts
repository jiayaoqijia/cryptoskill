import { WalletProvider, type Network } from "@coinbase/agentkit";

/**
 * AgentKit.from() always needs a wallet provider: without one it asks for CDP API keys.
 * The Viper402 safety check is a read-only HTTP call and never signs or sends anything,
 * so this example plugs in a wallet provider that holds no key and refuses every
 * signing or transfer request. Swap it for a real provider (CDP, Viem, Privy, ...)
 * once you want the agent to execute the trades this check approves.
 */
export class ReadOnlyBaseWalletProvider extends WalletProvider {
  getAddress(): string {
    return "0x0000000000000000000000000000000000000000";
  }

  getNetwork(): Network {
    return { protocolFamily: "evm", networkId: "base-mainnet", chainId: "8453" };
  }

  getName(): string {
    return "read-only-base-demo";
  }

  async getBalance(): Promise<bigint> {
    return 0n;
  }

  async nativeTransfer(): Promise<string> {
    throw new Error("ReadOnlyBaseWalletProvider cannot sign or send transactions (no private key).");
  }
}
