// SYNTHETIC VULNERABLE FIXTURE (C#) — DO NOT USE IN PRODUCTION.
using System;
using System.Net.Http;
using System.Security.Cryptography;

public class VulnerableDotNetCrypto
{
    public byte[] EncryptEcb(byte[] data, byte[] key)
    {
        using var aes = Aes.Create();
        aes.Mode = CipherMode.ECB;
        aes.Key = key;
        return aes.EncryptEcb(data, PaddingMode.PKCS7);
    }

    public byte[] WeakHash(byte[] input)
    {
        using var md5 = MD5.Create();
        return md5.ComputeHash(input);
    }

    public HttpClientHandler InsecureTlsHandler()
    {
        return new HttpClientHandler
        {
            ServerCertificateCustomValidationCallback = (msg, cert, chain, errs) => true
        };
    }
}
