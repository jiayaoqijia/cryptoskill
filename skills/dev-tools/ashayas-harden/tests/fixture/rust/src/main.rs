fn main() {
    let provider = rustls::crypto::ring::default_provider();
    let cert = rcgen::generate_simple_self_signed(vec!["localhost".into()]).unwrap();
    let _ = (provider, cert);
}
