# SYNTHETIC VULNERABLE FIXTURE (Ruby) — DO NOT USE IN PRODUCTION.
require "openssl"
require "digest"
require "net/http"

def encrypt_ecb_ruby(key, plaintext)
  cipher = OpenSSL::Cipher.new("aes-128-ecb")
  cipher.encrypt
  cipher.key = key
  cipher.update(plaintext) + cipher.final
end

def weak_digest_ruby(secret)
  Digest::SHA1.hexdigest(secret)
end

def insecure_http_ruby(uri)
  http = Net::HTTP.new(uri.host, uri.port)
  http.use_ssl = true
  http.verify_mode = OpenSSL::SSL::VERIFY_NONE
  http
end
