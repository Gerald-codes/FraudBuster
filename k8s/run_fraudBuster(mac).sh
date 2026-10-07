#!/usr/bin/env bash
set -euo pipefail

NS=fraud-buster
HOST=fraudbuster.local

echo "==> 1) Starting Minikube (4 CPU / 8GB RAM)..."
minikube start --cpus=4 --memory=8192

# 2. Wait for cluster
echo "Waiting for cluster..."
kubectl wait --for=condition=ready node/minikube --timeout=120s

# 3. Enable ingress
echo "==> 2) Enabling ingress..."
minikube addons enable ingress

# 4. Wait for ingress controller
echo "Waiting for ingress controller..."
kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=180s

# 5. Enable metrics-server
echo "Enabling metrics-server..."
minikube addons enable metrics-server

# 6. Wait for metrics-server
echo "Waiting for metrics-server..."
kubectl wait --namespace kube-system \
  --for=condition=available deployment/metrics-server \
  --timeout=180s

# 7. Verify everything
echo "Verifying addons..."
minikube addons list | grep enabled

# 8. Check pods
echo "Checking system pods..."
kubectl get pods -n kube-system
kubectl get pods -n ingress-nginx

echo ""
echo "Cluster is ready!"
echo ""
echo "Next steps:"
echo "1. Open a NEW terminal"
echo "2. Run: minikube tunnel"
echo "3. Enter your password when prompted"
echo "4. Keep that terminal open"
echo "5. Come back here to deploy your app"

echo "==> 3) Applying manifests (ns -> cfg -> pvc -> deploy -> svc -> ingress -> hpa)..."
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
if [ -z "${SCRAPER_API_KEY:-}" ] && [ -f ../.env ]; then
  SCRAPER_API_KEY=$(grep -E '^SCRAPER_API_KEY=' ../.env | cut -d= -f2-)
fi
if [ -z "${SCRAPER_API_KEY:-}" ]; then
  echo "ERROR: SCRAPER_API_KEY is not set. Export it or add it to .env in the project root." >&2
  exit 1
fi
kubectl -n "$NS" create secret generic scraper-api \
  --from-literal=SCRAPER_API_KEY="$SCRAPER_API_KEY" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f mongo-pvc.yaml
kubectl apply -f deployments.yaml
kubectl apply -f services.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa-services.yaml
kubectl apply -f scheduler-cronjob.yaml  # NEW

echo "==> 4) Waiting for pods to be Running in namespace: $NS ...\n The first time might take up to 10mins."

kubectl wait --for=condition=available --all deployments -n fraud-buster --timeout=600s

echo "CronJob status:"
kubectl get cronjobs -n fraud-buster
echo ""

echo "==> 5) Reminder: in a new terminal run 'minikube tunnel' and keep it open."
echo "    Press ENTER after you started 'sudo minikube tunnel' in another terminal."
read -r

echo "==> 6) Ensure /etc/hosts has: '127.0.0.1 $HOST'"

if grep -q "127.0.0.1[[:space:]]$HOST" /etc/hosts 2>/dev/null; then
  echo "/etc/hosts already contains '127.0.0.1 $HOST'"
else
  echo "Missing entry in /etc/hosts. Adding '127.0.0.1 $HOST'..."
  echo "127.0.0.1 $HOST" | sudo tee -a /etc/hosts > /dev/null
  echo "Added '127.0.0.1 $HOST' to /etc/hosts"
fi

echo "==> 7) Test Url"
curl "http://fraudbuster.local/"

echo "Completed deployment!"