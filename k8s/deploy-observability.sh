#!/usr/bin/env bash
# Deploy Prometheus + Grafana into the fraud-buster namespace.
# Run after run_fraudBuster(mac).sh, from the k8s/ folder.
set -euo pipefail
cd "$(dirname "$0")"

kubectl create configmap grafana-dashboards -n fraud-buster \
  --from-file=fraudbuster.json=../observability/grafana/dashboards/fraudbuster.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f observability.yaml
kubectl rollout status deployment/prometheus -n fraud-buster --timeout=180s
kubectl rollout status deployment/grafana -n fraud-buster --timeout=180s

echo ""
echo "Open the dashboards with port-forwards (each in its own terminal):"
echo "  kubectl port-forward -n fraud-buster svc/grafana 3000:3000     -> http://localhost:3000"
echo "  kubectl port-forward -n fraud-buster svc/prometheus 9090:9090  -> http://localhost:9090"
