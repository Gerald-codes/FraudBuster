@echo off
setlocal EnableDelayedExpansion

set NS=fraud-buster
set HOST=fraudbuster.local

echo ==^> 1) Starting Minikube (4 CPU / 8GB RAM)...
minikube start --cpus=4 --memory=8192

REM 2. Wait for cluster
echo Waiting for cluster...
kubectl wait --for=condition=ready node/minikube --timeout=120s

REM 3. Enable ingress
echo ==^> 2) Enabling ingress...
minikube addons enable ingress

REM 4. Wait for ingress controller
echo Waiting for ingress controller...
kubectl wait --namespace ingress-nginx --for=condition=ready pod --selector=app.kubernetes.io/component=controller --timeout=180s

REM 5. Enable metrics-server
echo Enabling metrics-server...
minikube addons enable metrics-server

REM 6. Wait for metrics-server
echo Waiting for metrics-server...
kubectl wait --namespace kube-system --for=condition=available deployment/metrics-server --timeout=180s

REM 7. Verify everything
echo Verifying addons...
minikube addons list | findstr /i "enabled"

REM 8. Check pods
echo Checking system pods...
kubectl get pods -n kube-system
kubectl get pods -n ingress-nginx

echo.
echo ✅ Cluster is ready!
echo.
echo Next steps:
echo 1. Open a NEW terminal (Command Prompt or PowerShell)
echo 2. Run: minikube tunnel
echo 3. Enter your password when prompted
echo 4. Keep that terminal open
echo 5. Come back here to deploy your app

echo ==^> 3) Applying manifests (ns -^> cfg -^> pvc -^> deploy -^> svc -^> ingress -^> hpa)...
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f mongo-pvc.yaml
kubectl apply -f deployments.yaml
kubectl apply -f services.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa-all-services.yaml

echo ==^> 4) Waiting for pods to be Running in namespace: %NS% ...
kubectl wait --for=condition=available --all deployments -n %NS% --timeout=300s

echo ==^> 5) Reminder: in a new terminal run 'minikube tunnel' and keep it open.
echo     Press ENTER after you started 'minikube tunnel' in another terminal.
pause > nul

echo ==^> 6) Ensure hosts file has: '127.0.0.1 %HOST%'

REM Check if entry exists in hosts file
findstr /C:"127.0.0.1 %HOST%" %SystemRoot%\System32\drivers\etc\hosts > nul 2>&1
if %errorlevel% equ 0 (
    echo ✅ hosts file already contains '127.0.0.1 %HOST%'
) else (
    echo ⚠️  Missing entry in hosts file. Adding '127.0.0.1 %HOST%'...
    echo 127.0.0.1 %HOST% >> %SystemRoot%\System32\drivers\etc\hosts
    echo ✅ Added '127.0.0.1 %HOST%' to hosts file
)

echo ==^> 7) Test Url
curl -sS -m 50 "http://%HOST%/" 2>nul | findstr /n "^" | findstr "^[1-9]: ^1[0-9]: ^20:"

echo.
echo ✅ Completed deployment!

endlocal
pause
