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
minikube start --cpus=4 --memory=7000  --driver=docker

REM ==== Step 2: Enable required addons ====
minikube addons enable ingress
minikube addons enable metrics-server

REM Wait for ingress-nginx-controller pod to be ready (max 5 minutes)
kubectl wait --namespace ingress-nginx --for=condition=ready pod --selector=app.kubernetes.io/component=controller --timeout=300s


minikube addons list

REM ==== Step 3: Get pods in system namespaces ====
kubectl get pods -n kube-system
kubectl get pods -n ingress-nginx

REM ==== Step 4: Deploy K8s resources ====
cd k8s
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
if not defined SCRAPER_API_KEY if exist ..\.env for /f "usebackq tokens=1,* delims==" %%A in ("..\.env") do if "%%A"=="SCRAPER_API_KEY" set "SCRAPER_API_KEY=%%B"
if not defined SCRAPER_API_KEY (
    echo ERROR: SCRAPER_API_KEY is not set. Set it or add it to .env in the project root.
    exit /b 1
)
kubectl -n fraud-buster create secret generic scraper-api --from-literal=SCRAPER_API_KEY=%SCRAPER_API_KEY% --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f mongo-pvc.yaml
kubectl apply -f deployments.yaml
kubectl apply -f services.yaml

echo   - Waiting for ingress controller to be ready...
timeout /t 30 /nobreak

echo   - Applying ingress...
kubectl apply -f ingress.yaml

kubectl apply -f hpa-services.yaml
kubectl apply -f scheduler-cronjob.yaml

echo   - Applying scheduler CronJob...
kubectl apply -f scheduler-cronjob.yaml
kubectl wait --for=condition=available --all deployments -n fraud-buster --timeout=300s

if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Some deployments may not be ready yet
    echo Continuing with setup...
) else (
    echo [STEP 5] ✓ All deployments ready!
)
echo.

REM ==== Step 6: Display pod status ====
echo [STEP 6] Current pod status:
kubectl get pods -n fraud-buster
echo.

REM ==== Step 7: Run initial scheduler job ====
echo ========================================
echo  Running Initial Data Refresh
echo ========================================
echo.
echo The scheduler will now scrape and analyze 5 products.
echo This provides initial data for testing.
echo Expected time: 2-3 minutes
echo.
echo   - Triggering initial scheduler run...
kubectl create job --from=cronjob/scheduler-cronjob initial-run -n fraud-buster

echo [STEP 4b] Waiting for initial data refresh to complete...
echo This will scrape and analyze 5 products (may take 2-3 minutes)...
echo.

REM Wait for job to complete (max 10 minutes)
kubectl wait --for=condition=complete job/initial-run -n fraud-buster --timeout=300s

if %ERRORLEVEL% EQU 0 (
    echo [STEP 4b] ✓ Initial data refresh completed successfully!
) else (
    echo [WARNING] Initial refresh taking longer than expected or failed
    echo You can check progress with: kubectl logs job/initial-run -n fraud-buster
)
echo.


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
