#!/bin/sh
# Known-answer fixture: unquoted secrets in shell. Fake values only — none may be printed.
export SECRET_KEY=Kd3nF8vB1xQ6zM9wR2tY
curl -k -H "Authorization: Bearer Jp5sL0aG4hD7cV2nB8mZ" https://api.vendor-a.test:8443/v1/sync
curl -u admin:Pw7rT2yU9iO4pA1s https://api.vendor-a.test/v1/admin
curl -H "X-Api-Key: Hk2jL5mN8bV1cX4z" https://api.vendor-a.test/v1/keys
mysql -h db.vendor-a.test -u app -pMy5qL8wE2rT6yU0i appdb
openssl enc -aes-256-cbc -k Os4dF7gH1jK3lZ9x -in a -out b
