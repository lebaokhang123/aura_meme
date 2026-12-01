@echo off
setlocal
set "AURAMEME_AZURE_LAUNCHER=%~f0"
powershell.exe -NoLogo -NoProfile -Command "$src=[IO.File]::ReadAllText($env:AURAMEME_AZURE_LAUNCHER); & ([scriptblock]::Create(($src -split '(?m)^# AZURE_POWERSHELL\r?$',2)[1]))"
exit /b %errorlevel%
# AZURE_POWERSHELL
$ErrorActionPreference = 'Stop'
$group = 'rg-aurameme-public-eastasia'
$vm = 'aurameme-public'
$hostName = 'aurameme-showcase-v110.eastasia.cloudapp.azure.com'
$url = "https://$hostName"
$portal = 'https://portal.azure.com'

$command = Get-Command az,az.cmd -ErrorAction SilentlyContinue | Select-Object -First 1
$installed = Join-Path $env:ProgramFiles 'Microsoft SDKs\Azure\CLI2\python.exe'
$az = if ($command -and $command.Source -like '*.cmd') {
    Join-Path (Split-Path (Split-Path $command.Source)) 'python.exe'
} elseif (Test-Path -LiteralPath $installed) {
    $installed
} elseif ($command -and $command.Source -like '*.exe') {
    $command.Source
}

function Invoke-Azure {
    if (!$az -or !(Test-Path -LiteralPath $az)) {
        throw 'Khong tim thay Azure CLI. Cai Azure CLI cho Windows va chay az login.'
    }
    if ($az -like '*python.exe') {
        $answer = & $az -IBm azure.cli @args --only-show-errors
    } else {
        $answer = & $az @args --only-show-errors
    }
    if ($LASTEXITCODE) { throw 'Azure CLI bao loi. Xem chi tiet phia tren.' }
    $answer
}

function Get-AuraMemeTarget {
    $accounts = Invoke-Azure account list --all -o json | ConvertFrom-Json
    $eligible = @($accounts | Where-Object { $_.name -eq 'Azure for Students' -and $_.state -eq 'Enabled' })
    if ($eligible.Count -ne 1) { throw 'Can dung mot subscription Azure for Students Enabled.' }
    $sub = $eligible[0].id
    $account = Invoke-Azure account show --subscription $sub -o json | ConvertFrom-Json
    if ($account.environmentName -ne 'AzureCloud') { throw 'Subscription khong nam tren AzureCloud.' }
    $item = Invoke-Azure vm show -g $group -n $vm --subscription $sub -o json | ConvertFrom-Json
    $expected = "/subscriptions/$sub/resourceGroups/$group/providers/Microsoft.Compute/virtualMachines/$vm"
    if ($item.id -ne $expected -or $item.location -ne 'eastasia' -or $item.hardwareProfile.vmSize -ne 'Standard_B2als_v2') {
        throw 'VM khong khop cau hinh AuraMeme da xac nhan.'
    }
    $pip = Invoke-Azure network public-ip show -g $group -n aurameme-ip --subscription $sub -o json | ConvertFrom-Json
    if ($pip.dnsSettings.fqdn -ne $hostName -or $pip.sku.name -ne 'Standard') {
        throw 'Hostname hoac dia chi Azure public khong khop.'
    }
    $sub
}

function Get-AuraMemeState([string]$subscription) {
    $query = "instanceView.statuses[?starts_with(code, 'PowerState/')].code | [0]"
    $state = Invoke-Azure vm get-instance-view -g $group -n $vm --subscription $subscription --query $query -o tsv
    if (!$state) { throw 'Azure chua tra trang thai nguon VM.' }
    $state
}

function Wait-AuraMemeReady {
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $ready = Invoke-RestMethod -Uri "$url/ready" -TimeoutSec 5
            if ($ready.status -eq 'ready') { return }
        } catch {
            # The Azure power state can precede network and application readiness.
        }
        Start-Sleep -Seconds 4
    }
    throw 'HTTPS readiness chua dat. Kiem tra Azure Portal va thu lai muc 3.'
}

while ($true) {
    Write-Host ''
    Write-Host 'AURAMEME AZURE MANAGER'
    Write-Host '1 - Bat website'
    Write-Host '2 - Tat website (deallocate)'
    Write-Host '3 - Kiem tra trang thai VM'
    Write-Host '4 - Mo website tren trinh duyet'
    Write-Host '5 - Mo Azure Portal'
    Write-Host '0 - Thoat'
    [Console]::Write('Chon: ')
    $choice = [Console]::ReadLine()
    if ($null -eq $choice -or $choice.Trim() -eq '0') { break }
    try {
        switch ($choice.Trim()) {
            '1' {
                $sub = Get-AuraMemeTarget
                Invoke-Azure vm start -g $group -n $vm --subscription $sub -o none
                Wait-AuraMemeReady
                Write-Host "Website san sang: $url"
            }
            '2' {
                $sub = Get-AuraMemeTarget
                [Console]::Write('Xac nhan dung stack va deallocate? (y/N): ')
                if ([Console]::ReadLine() -ne 'y') { break }
                $state = Get-AuraMemeState $sub
                if ($state -ne 'PowerState/deallocated') {
                    if ($state -ne 'PowerState/running') {
                        throw "VM dang o $state. Hay bat VM, doi san sang, sau do tat an toan."
                    }
                    $stop = 'set -eu; systemctl stop aurameme.service; test x$(docker inspect --format={{.State.Running}} aurameme-public-pg) = xfalse; echo AURAMEME_STOP_OK'
                    $proof = Invoke-Azure vm run-command invoke -g $group -n $vm --subscription $sub --command-id RunShellScript --scripts $stop --query 'value[0].message' -o tsv
                    if (($proof -join [Environment]::NewLine) -notmatch '(?m)^AURAMEME_STOP_OK\r?$') {
                        throw 'Chua xac nhan graceful shutdown. VM van duoc giu de kiem tra.'
                    }
                    Invoke-Azure vm deallocate -g $group -n $vm --subscription $sub -o none
                }
                if ((Get-AuraMemeState $sub) -ne 'PowerState/deallocated') {
                    throw 'Azure chua xac nhan Deallocated.'
                }
                Write-Host 'VM Deallocated. Azure ngung tinh compute. Disk va public IP van tinh phi.'
            }
            '3' {
                $sub = Get-AuraMemeTarget
                $state = Get-AuraMemeState $sub
                Write-Host "$vm : $state"
                if ($state -eq 'PowerState/deallocated') { Write-Host 'Compute ngung tinh phi; disk va IP van tinh phi.' }
            }
            '4' { Start-Process $url }
            '5' {
                $sub = Get-AuraMemeTarget
                Start-Process "$portal/#resource/subscriptions/$sub/resourceGroups/$group/providers/Microsoft.Compute/virtualMachines/$vm/overview"
            }
            default { Write-Host 'Lua chon khong hop le.' }
        }
    } catch {
        Write-Host "LOI: $($_.Exception.Message)" -ForegroundColor Red
    }
}
