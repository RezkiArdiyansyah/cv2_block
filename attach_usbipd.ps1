$ErrorActionPreference = "Stop"

$usbipd = (Get-Command usbipd.exe -ErrorAction Stop).Source
$wsl = (Get-Command wsl.exe -ErrorAction Stop).Source
$distribution = "Ubuntu-22.04"
$hardwareIds = @(
    "16c0:0483",
    "1a86:7523",
    "046d:085c"
)

# Pastikan distro WSL tujuan aktif sebelum memasang perangkat USB.
& $wsl -d $distribution --exec /bin/true
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$devices = & $usbipd list
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

foreach ($hardwareId in $hardwareIds) {
    $pattern = "^\s*\S+\s+$([regex]::Escape($hardwareId))\s+"
    $row = $devices |
        Where-Object { $_ -match $pattern } |
        Select-Object -First 1

    if (-not $row) {
        Write-Warning "USB device $hardwareId is not connected to Windows; skipping."
        continue
    }

    if ($row -match "\bAttached\b") {
        Write-Output "USB device $hardwareId is already attached."
        continue
    }

    if ($row -match "\bNot shared\b") {
        Write-Warning "USB device $hardwareId is not shared. Run usbipd bind as Administrator once."
        continue
    }

    if ($hardwareId -eq "046d:085c") {
        Write-Output "Enabling auto-attach for USB device $hardwareId."
        & $usbipd attach --wsl $distribution --hardware-id $hardwareId --auto-attach
    } else {
        Write-Output "Attaching USB device $hardwareId to WSL."
        & $usbipd attach --wsl $distribution --hardware-id $hardwareId
    }
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
