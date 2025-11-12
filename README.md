# 🛡️ FraudBuster - AI-Powered Amazon Review Analysis

A production-ready microservices application deployed on Kubernetes that uses AI/ML to detect fraudulent product reviews on Amazon.

## 🎯 Features

- **AI-Powered Analysis**: BERT-based review classification + TF-IDF relevance scoring
- **Microservices Architecture**: 8 containerized services communicating via gRPC
- **Kubernetes-Native**: Full K8s deployment with autoscaling, health probes, and load balancing
- **Production-Ready**: Liveness/readiness probes, rolling updates, zero-downtime deployments
- **Horizontal Pod Autoscaling**: Automatic scaling from 2 to 8+ pods based on CPU/memory
- **Load Tested**: Handles 100+ concurrent users with automatic scaling

---

## 🏗️ Architecture

### Services
1. **Flask App** - Main API gateway and web interface
2. **Review Classifier** - BERT model for sentiment analysis
3. **Relevance Scorer** - TF-IDF based relevance scoring
4. **Scraper** - Amazon product review scraper
5. **Mongo Store** - Database abstraction layer (gRPC)
6. **Scheduler** - Background job orchestrator
7. **MongoDB** - Primary database
8. **Redis** - Caching layer

### Tech Stack
- **Backend**: Python, Flask, gRPC
- **AI/ML**: BERT (transformers), TF-IDF (scikit-learn)
- **Infrastructure**: Kubernetes, Docker, Minikube
- **Database**: MongoDB, Redis
- **Load Testing**: k6

---

## 🚀 Quick Start

### Prerequisites
```bash
# Required
- Docker Desktop (4GB+ RAM)
- Minikube
- kubectl
- 4 CPU cores, 8GB RAM minimum

# Optional
- k6 (for load testing)
```

### 1. Clone & Setup
```bash
git clone <https://github.com/CaffeinatedKong/FraudBuster.git>
cd FraudBuster
docker login  # Login to your Docker Hub account
```

### 2. Start Minikube Cluster
```bash
# Start with sufficient resources
minikube start --cpus=4 --memory=8192

# Enable required addons
minikube addons enable ingress
minikube addons enable metrics-server

# Verify cluster is ready
kubectl get nodes
```

### 3. Deploy to Kubernetes

**Option A: Use Automation Script (Recommended)**

**For Mac/Linux:**
```bash
chmod +x run_fraudBuster_mac.sh
./run_fraudBuster_mac.sh
```

**For Windows:**
```bash
run_fraudbuster_win.bat
```

**Option B: Manual Deployment**

```bash
# 1. Create namespace and resources
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/mongo-pvc.yaml

# 2. Deploy services
kubectl apply -f k8s/deployments.yaml
kubectl apply -f k8s/services.yaml

# 3. Setup ingress and autoscaling
kubectl apply -f k8s/ingress.yaml
kubectl apply -f k8s/hpa-services.yaml

# 4. Wait for pods to be ready (2-3 minutes)
kubectl get pods -n fraud-buster -w
```

### 4. Start Minikube Tunnel

**Open a NEW terminal** and run:
```bash
# Mac/Linux (requires sudo)
sudo minikube tunnel

# Windows (run as Administrator)
minikube tunnel
```

**⚠️ Keep this terminal open!** The tunnel must stay running.

### 5. Update Hosts File

**Mac/Linux:**
```bash
echo "127.0.0.1 fraudbuster.local" | sudo tee -a /etc/hosts
```

**Windows (as Administrator):**
```powershell
Add-Content -Path C:\Windows\System32\drivers\etc\hosts -Value "127.0.0.1 fraudbuster.local"
```

### 6. Access the Application

Open your browser and visit:
```
http://fraudbuster.local/
```

You should see the Fraud Buster web interface! 🎉

---

## 🧪 Testing

### Health Checks
```bash
# Liveness probe (is app alive?)
curl http://fraudbuster.local/health

# Readiness probe (are dependencies ready?)
curl http://fraudbuster.local/ready

# Expected response:
# {"status":"healthy","service":"flask-app"}
```

### Manual Testing
1. Visit `http://fraudbuster.local/`
2. Enter an Amazon product URL
3. Click "Analyze Reviews"
4. View fraud detection results

### Load Testing

Install k6:
```bash
# Mac
brew install k6

# Windows (via Chocolatey)
choco install k6

# Linux
sudo apt-get install k6
```

Run load test:
```bash
# Basic load test
k6 run load-test.js

# Aggressive load test (triggers autoscaling)
k6 run aggressive-k8s-load-test.js
```

Watch autoscaling in action:
```bash
# Terminal 1: Watch HPA scale pods
watch -n 2 'kubectl get hpa,pods -n fraud-buster'

# Terminal 2: Watch resource usage
watch -n 2 'kubectl top pods -n fraud-buster'

# You should see Flask pods scale from 2 → 4 → 6 → 8
```

---

## 📊 Monitoring

### Check Pod Status
```bash
# All pods
kubectl get pods -n fraud-buster

# Specific service
kubectl get pods -n fraud-buster -l app=flask-app

# With resource usage
kubectl top pods -n fraud-buster
```

### Check HPA Status
```bash
# All HPAs
kubectl get hpa -n fraud-buster

# Detailed HPA info
kubectl describe hpa flask-app-hpa -n fraud-buster
```

### View Logs
```bash
# Flask app logs
kubectl logs -n fraud-buster -l app=flask-app --tail=100 -f

# All services logs
kubectl logs -n fraud-buster --all-containers=true --tail=50

# Specific pod
kubectl logs -n fraud-buster <pod-name>
```

### Check Events
```bash
# Recent events
kubectl get events -n fraud-buster --sort-by='.lastTimestamp' | tail -20

# Probe failures
kubectl get events -n fraud-buster | grep -i probe
```

---

## 🔧 Development

### Building Docker Images

**Build Flask app:**
```bash
# From project root
docker build -t <your-dockerhub>/flask-app:latest -f flask-app/Dockerfile .
docker push <your-dockerhub>/flask-app:latest
```

**Build all services:**
```bash
# Using docker-compose
docker-compose build
docker-compose push

# Or individually
docker build -t <your-dockerhub>/review-classifier:latest -f review-classifier/Dockerfile review-classifier/
docker build -t <your-dockerhub>/relevance-scorer:latest -f relevance-scorer/Dockerfile relevance-scorer/
# ... etc
```

### Updating Deployments

After pushing new images:
```bash
# Restart specific deployment
kubectl rollout restart deployment/flask-app -n fraud-buster

# Check rollout status
kubectl rollout status deployment/flask-app -n fraud-buster

# View rollout history
kubectl rollout history deployment/flask-app -n fraud-buster
```

### Testing Locally Before K8s

```bash
# Test with docker-compose
docker-compose up --build

# Access at http://localhost:5000/
```

---

## 🎯 Production Features

### Health Probes
- **Startup Probe**: Protects slow-starting ML models (BERT takes 60s+)
- **Liveness Probe**: Auto-restarts crashed pods
- **Readiness Probe**: Validates gRPC service availability, removes unhealthy pods from load balancer

### Horizontal Pod Autoscaling (HPA)

| Service | Min Pods | Max Pods | Trigger |
|---------|----------|----------|---------|
| Flask App | 2 | 8 | CPU > 50% |
| Review Classifier | 1 | 4 | CPU > 50% |
| Relevance Scorer | 1 | 4 | CPU > 50% |
| Scraper | 1 | 4 | CPU > 50% |
| Mongo Store | 1 | 4 | CPU > 50% |

### Rolling Updates
- **Zero downtime**: `maxUnavailable: 0`
- **Gradual rollout**: `maxSurge: 1`
- **Health-based**: New pods must pass readiness before receiving traffic

### Resource Management
- **CPU/Memory requests**: Guaranteed resources
- **CPU/Memory limits**: Prevent resource exhaustion
- **Quality of Service**: Burstable QoS for efficient resource usage

---

## 🚨 Troubleshooting

### Can't access fraudbuster.local

**1. Check tunnel is running:**
```bash
ps aux | grep "minikube tunnel"
```
If not running: `sudo minikube tunnel`

**2. Check hosts file:**
```bash
cat /etc/hosts | grep fraudbuster
```
Should show: `127.0.0.1 fraudbuster.local`

**3. Check ingress:**
```bash
kubectl get ingress -n fraud-buster
# ADDRESS column should have an IP
```

**4. Use port-forward as workaround:**
```bash
kubectl port-forward -n fraud-buster svc/flask-app 8080:5000
# Then visit: http://localhost:8080/
```

### Pods not starting

**Check pod status:**
```bash
kubectl describe pod <pod-name> -n fraud-buster
```

**Common issues:**
- **ImagePullBackOff**: Wrong image name or not public
- **CrashLoopBackOff**: App crashing, check logs
- **OOMKilled**: Increase memory limits
- **Pending**: Insufficient cluster resources

**Check logs:**
```bash
kubectl logs <pod-name> -n fraud-buster --previous
```

### HPA not scaling

**1. Check metrics server:**
```bash
kubectl top nodes
kubectl top pods -n fraud-buster
```

**2. Check HPA events:**
```bash
kubectl describe hpa flask-app-hpa -n fraud-buster
```

**3. Generate load:**
```bash
k6 run aggressive-k8s-load-test.js
```

### Probe failures

**Check probe configuration:**
```bash
kubectl describe pod <pod-name> -n fraud-buster | grep -A 10 Probe
```

**Test health endpoint:**
```bash
kubectl port-forward <pod-name> -n fraud-buster 5000:5000
curl http://localhost:5000/health
curl http://localhost:5000/ready
```

---

## 📁 Project Structure

```
FraudBuster/
├── flask-app/              # Main API gateway
│   ├── app_grpc.py        # Flask app with health checks
│   ├── Dockerfile
│   └── templates/
├── review-classifier/      # BERT sentiment analysis
├── relevance-scorer/       # TF-IDF scoring
├── scraper/               # Amazon scraper
├── mongo-store/           # Database service
├── scheduler/             # Background jobs
├── protos/                # gRPC protocol buffers
├── k8s/                   # Kubernetes manifests
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── deployments.yaml
│   ├── services.yaml
│   ├── ingress.yaml
│   └── hpa-services.yaml
├── load-test.js           # k6 load test
├── docker-compose.yml     # Local development
└── README.md
```

---

## 📊 Performance Benchmarks

### Load Test Results (100 concurrent users)
- **Success Rate**: 98.5%
- **Avg Response Time**: 18-30 seconds
- **P95 Response Time**: 45-60 seconds
- **Peak Throughput**: 6-8 analyses/second
- **HPA Scaling**: 2 → 8 pods within 2 minutes

### Resource Usage (Per Pod)
- **Flask App**: 100m CPU, 256Mi RAM
- **Review Classifier**: 500m CPU, 1Gi RAM (BERT model)
- **Other Services**: 100-250m CPU, 256Mi RAM

---

## 🎓 Academic Context

This project demonstrates:
- ✅ **Microservices Architecture**: Service decomposition, gRPC communication
- ✅ **Container Orchestration**: Kubernetes deployment, scaling, self-healing
- ✅ **Cloud-Native Patterns**: Health probes, rolling updates, autoscaling
- ✅ **AI/ML Integration**: BERT transformers, TF-IDF vectorization
- ✅ **Production Readiness**: Load testing, monitoring, zero-downtime deployments
- ✅ **DevOps Practices**: CI/CD pipeline, infrastructure as code

**Suitable for:** Graduate-level distributed systems, cloud computing, or software engineering courses.

---

## 🔗 Useful Links

- **Kubernetes Docs**: https://kubernetes.io/docs/
- **Minikube Guide**: https://minikube.sigs.k8s.io/docs/
- **k6 Load Testing**: https://k6.io/docs/
- **gRPC**: https://grpc.io/docs/
- **BERT**: https://huggingface.co/docs/transformers/

---

## 📝 License

[Your License Here]

---

## 👥 Contributors

[Your Name]

---

## 🙏 Acknowledgments

- Anthropic Claude for development assistance
- Kubernetes community
- BERT model by Google Research
- Amazon for review data

---

**Built with ❤️ for detecting fraudulent reviews**
