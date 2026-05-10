param(
    [Parameter(Mandatory=$true)]
    [string]$PodName,

    [string]$Namespace = "default",
    [string]$OutputDir = "captures"
)

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
kubectl get pod $PodName -n $Namespace -o json | Out-File -Encoding utf8 "$OutputDir\pod.json"
kubectl get events -n $Namespace -o json | Out-File -Encoding utf8 "$OutputDir\events.json"
kubectl logs $PodName -n $Namespace --previous 2>$null | Out-File -Encoding utf8 "$OutputDir\previous.log"

Write-Host "Captured pod.json, events.json, and previous.log in $OutputDir"
