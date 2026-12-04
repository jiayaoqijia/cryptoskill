resource "aws_kms_key" "release_signing" {
  description              = "signs release manifests"
  customer_master_key_spec = "ECC_NIST_P256"
  key_usage                = "SIGN_VERIFY"
}
