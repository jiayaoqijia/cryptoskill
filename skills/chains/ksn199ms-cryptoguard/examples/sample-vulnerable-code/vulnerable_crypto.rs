// SYNTHETIC VULNERABLE FIXTURE (Rust) — DO NOT USE IN PRODUCTION.
use md5::{Digest, Md5};

pub fn weak_digest(data: &[u8]) -> Vec<u8> {
    let mut hasher = Md5::new();
    hasher.update(data);
    hasher.finalize().to_vec()
}

pub fn build_insecure_client() {
    // Pattern representative of reqwest danger_accept_invalid_certs(true)
    let _builder = "reqwest::Client::builder().danger_accept_invalid_certs(true)";
    // Actual call pattern for static rule fixtures:
    let _ = client_builder_danger_accept_invalid_certs_stub();
}

fn client_builder_danger_accept_invalid_certs_stub() -> bool {
    true
}

pub fn ecb_marker_example() {
    let _mode = ecb::Encryptor::<()>::new();
}
