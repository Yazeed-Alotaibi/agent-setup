$ErrorActionPreference = 'Stop'
$installer = Join-Path $PSScriptRoot 'bootstrap.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $installer install @args
} else {
    & python $installer install @args
}
exit $LASTEXITCODE
