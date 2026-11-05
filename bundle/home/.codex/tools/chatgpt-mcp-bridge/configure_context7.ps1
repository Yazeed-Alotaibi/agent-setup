$ErrorActionPreference = 'Stop'
$secret = Read-Host 'Paste your Context7 API key (input is hidden)' -AsSecureString
if ($secret.Length -eq 0) { throw 'No key supplied; nothing changed.' }
try {
    $credential = New-Object System.Net.NetworkCredential('', $secret)
    [Environment]::SetEnvironmentVariable('CONTEXT7_API_KEY', $credential.Password, 'User')
    Write-Host 'Context7 key saved in your Windows user environment. The bridge can now retest the connection.'
} finally {
    $credential = $null
    $secret.Dispose()
}
