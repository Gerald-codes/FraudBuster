@echo off
REM =====================
REM = DEV ENV SETUP BAT =
REM =====================

REM ==== Step 0: Clean up previous state ====

echo Stopping existing Minikube clusters and cleaning Docker...
minikube delete --all --purge

docker container prune -f
docker image prune -f

REM ==== Step 1: Start Minikube ====
echo Starting fresh Minikube cluster...
minikube start --cpus=4 --memory=7943 --driver=docker

REM ==== Step 2: Enable required addons ====
minikube addons enable ingress
minikube addons enable metrics-server

REM Wait for ingress-nginx-controller pod to be ready (max 5 minutes)
kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=300s

minikube addons list

REM ==== Step 3: Get pods in system namespaces ====
kubectl get pods -n kube-system
kubectl get pods -n ingress-nginx

REM ==== Step 4: Deploy K8s resources ====
cd k8s
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f mongo-pvc.yaml
kubectl apply -f deployments.yaml
kubectl apply -f services.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa-services.yaml

REM Wait until all deployments are READY in the fraud-buster namespace (max 5 minutes)
kubectl wait --for=condition=available --all deployments -n fraud-buster --timeout=300s

REM ==== Step 5: Prompt for 'minikube tunnel' in admin terminal ====
echo.
echo Please run 'minikube tunnel' in a separate ADMINISTRATIVE terminal.
pause

REM ==== Step 6: Ensure hosts file entry ====
set "HOSTS_PATH=%SystemRoot%\System32\drivers\etc\hosts"
findstr /C:"127.0.0.1 fraudbuster.local" "%HOSTS_PATH%" >nul
if %ERRORLEVEL% NEQ 0 (
    echo Adding '127.0.0.1 fraudbuster.local' to hosts file...
    echo 127.0.0.1 fraudbuster.local >> "%HOSTS_PATH%"
    echo [INFO] Added '127.0.0.1 fraudbuster.local' to hosts file.
) else (
    echo [INFO] hosts file already contains '127.0.0.1 fraudbuster.local'.
)

REM ==== Step 7: Test app URL with curl ====
curl http://fraudbuster.local

echo.
echo =====================
echo =  Setup complete!  =
echo =====================
pause
