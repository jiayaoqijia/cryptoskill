<?php
// SYNTHETIC VULNERABLE FIXTURE (PHP) — DO NOT USE IN PRODUCTION.

function encrypt_ecb_php(string $data, string $key): string|false {
    return openssl_encrypt($data, 'aes-128-ecb', $key, OPENSSL_RAW_DATA);
}

function hash_password_php(string $password): string {
    return md5($password);
}

function insecure_curl_php(string $url) {
    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    return $ch;
}
