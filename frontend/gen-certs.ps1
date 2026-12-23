$cert = New-SelfSignedCertificate -DnsName "localhost" -CertStoreLocation "cert:\CurrentUser\My" -KeyExportPolicy Exportable -NotAfter (Get-Date).AddYears(1)
$certPath = "D:\Agent development\qinlo business\liteframe\frontend\certs\localhost.pem"
$keyPath = "D:\Agent development\qinlo business\liteframe\frontend\certs\localhost-key.pem"
mkdir -Force "D:\Agent development\qinlo business\liteframe\frontend\certs" | Out-Null

$b64 = [Convert]::ToBase64String($cert.RawData, [Base64FormattingOptions]::InsertLineBreaks)
"-----BEGIN CERTIFICATE-----`n$b64`n-----END CERTIFICATE-----" | Out-File -FilePath $certPath -Encoding ASCII -NoNewline

$key = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
$keyBytes = $key.ExportRSAPrivateKey()
$b64Key = [Convert]::ToBase64String($keyBytes, [Base64FormattingOptions]::InsertLineBreaks)
"-----BEGIN PRIVATE KEY-----`n$b64Key`n-----END PRIVATE KEY-----" | Out-File -FilePath $keyPath -Encoding ASCII -NoNewline

Remove-Item $cert.PSPath -Force
Write-Output "SSL certs generated successfully"