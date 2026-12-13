[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Development', 'Production')][string]$Mode,
    [Parameter(Mandatory)][string]$InstallerPath,
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$Thumbprint,
    [uri]$TimestampUrl,
    [string]$SignTool = 'signtool.exe'
)

$ErrorActionPreference = 'Stop'
$installer = (Resolve-Path -LiteralPath $InstallerPath).ProviderPath
if ((Split-Path -Leaf $installer) -ne 'OpenGuardKids-Agent-Lab-x64-Setup.exe') {
    throw 'Select the standalone x64 installer with its matching ZIP in the same directory.'
}
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$Thumbprint"
if (-not $cert.HasPrivateKey -or -not ($cert.EnhancedKeyUsageList.ObjectId -contains '1.3.6.1.5.5.7.3.3')) {
    throw 'A Code Signing certificate with an accessible private key is required in CurrentUser\My.'
}
if ($Mode -eq 'Production' -and ($cert.Subject -eq $cert.Issuer -or -not $TimestampUrl -or $TimestampUrl.Scheme -ne 'https')) {
    throw 'Production requires a public CA certificate and an HTTPS RFC 3161 timestamp service.'
}
if ($Mode -eq 'Production') {
    $chain = New-Object Security.Cryptography.X509Certificates.X509Chain
    try {
        if (-not $chain.Build($cert)) { throw 'The production certificate chain could not be validated.' }
    } finally { $chain.Dispose() }
}
$arguments = @('sign', '/fd', 'SHA256', '/sha1', $Thumbprint)
if ($TimestampUrl) { $arguments += @('/tr', $TimestampUrl.AbsoluteUri, '/td', 'SHA256') }
& $SignTool @arguments $installer
if ($LASTEXITCODE -ne 0) { throw 'SignTool sign failed.' }
$signature = Get-AuthenticodeSignature -LiteralPath $installer
if (-not $signature.SignerCertificate -or $signature.SignerCertificate.Thumbprint -ne $Thumbprint) {
    throw 'The installer signature does not match the requested certificate.'
}
if ($Mode -eq 'Production') {
    & $SignTool verify /pa /all /tw $installer
    if ($LASTEXITCODE -ne 0 -or $signature.Status -ne 'Valid' -or -not $signature.TimeStamperCertificate) {
        throw 'The timestamped Authenticode signature did not validate.'
    }
} elseif ($signature.Status -notin 'Valid', 'NotTrusted') {
    throw "Development signature check failed: $($signature.Status)"
} else {
    Write-Host "Development Authenticode status: $($signature.Status)."
}
& (Join-Path $PSScriptRoot 'test-release.ps1') -OutputDirectory (Split-Path -Parent $installer) -RequireInstaller -WriteChecksums
