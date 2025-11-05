# FraudBuster - Local Kubernetes Setup (Minikube Ingress Addon)

This README shows you how to run and develop the FraudBuster project on a local Kubernetes cluster using **Minikube's built-in ingress addon**—no Helm required. These steps ensure your app is reachable at `fraudbuster.local` via browser and APIs, regardless of your OS or Docker driver.

***

## 🚀 Quick Start for Cloning & Running

### 1. **Clone the Repository & Login to Docker Hub**
```sh
git clone <your-repo-url>
cd Fraud-Buster
docker login
```

### 2. **Start Minikube (with enough memory/CPU)**
```sh
minikube start --cpus=4 --memory=8192
```

### 3. **Enable Ingress Controller (Minikube Addon)**
```sh
minikube addons enable ingress
```
This sets up nginx-ingress in your cluster as an internal addon.

### 4. **Deploy All Kubernetes Manifests**
```sh
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/mongo-pvc.yaml
kubectl apply -f k8s/deployments.yaml
kubectl apply -f k8s/services.yaml
kubectl apply -f k8s/ingress.yaml
```
Wait for all pods to show `Running`:
```sh
kubectl get pods -n fraud-buster -w
```

### 5. **Start Minikube Tunnel**
```sh
minikube tunnel
```
Run this in a new terminal window and keep it open (needed for LoadBalancer and Ingress to work with localhost on Windows/Mac/Docker).

### 6. **Update Your Hosts File**
Open your hosts file as administrator (`C:\Windows\System32\drivers\etc\hosts` on Windows, `/etc/hosts` on Mac/Linux).
Add this line:
```
127.0.0.1 fraudbuster.local
```
Save the changes. This sends `http://fraudbuster.local/` requests to your local computer, which Minikube tunnel routes to your Ingress.

### 7. **Access the App in Your Browser!**
Go to:
```
http://fraudbuster.local/
```
Or (if using a custom port in the ingress/service, like 30080):
```
http://fraudbuster.local:PORT/
```
You should see your Flask App running at the root endpoint (`/`).

***

## 💡 Notes for Development
- For every code change to a service:
  - Run `docker-compose build` and `docker-compose push`.
  - Then restart your deployment with:
    ```sh
    kubectl rollout restart deployment/<service> -n fraud-buster
    ```
- If anything is stuck or broken, you can reset the namespace:
  ```sh
  kubectl delete namespace fraud-buster
  # Then re-apply all manifest files
  ```
- To see logs from your Flask app:
  ```sh
  kubectl logs -l app=flask-app -n fraud-buster --tail=100 -f
  ```

***

## 🛠 Common Troubleshooting
- **Cannot access app at fraudbuster.local?**
  - Make sure you are running `minikube tunnel`.
  - Check your hosts file for `127.0.0.1 fraudbuster.local`.
  - Check that all pods are `Running` using `kubectl get pods -n fraud-buster`.
  - Run `kubectl get ingress -n fraud-buster` and `kubectl get svc -A | grep ingress` to see if your ingress and services are up.
- **Getting 404 in browser at `localhost`?**
  - Must use `fraudbuster.local` in the browser, not `localhost`.
- **Pods won't start?**
  - Check Docker image tags! Always build and push after changes; make sure service images are public or accessible from your local cluster.

***

## 📊 Diagram: How Local Access Works

```mermaid
graph TD;
  A[User's Browser -- fraudbuster.local --> B[127.0.0.1:80]]
  B -- minikube tunnel --> C[Minikube Ingress Controller (nginx)]
  C -- Kubernetes Service --> D[Flask-App Pod]
  C -- gRPC/API Requests --> E[Other Microservices]
  E -- DB Calls --> F[MongoDB, Redis]
```

**Legend:**
- You go to `fraudbuster.local` (127.0.0.1)
- `minikube tunnel` sends that to your Minikube nginx Ingress
- Ingress routes to Flask app via Kubernetes Service
- Flask app routes API/gRPC calls to your other microservices
- Other microservices talk to MongoDB/Redis as needed

***

## ✨ Useful Commands
- See all pods: `kubectl get pods -n fraud-buster`
- See logs: `kubectl logs <pod> -n fraud-buster`
- Check ingress: `kubectl get ingress -n fraud-buster`
- Rollout update: `kubectl rollout restart deployment/<service> -n fraud-buster`

***

## 📎 References
- [Minikube: Ingress Addon](https://kubernetes.io/docs/tasks/access-application-cluster/ingress-minikube/)
- [Minikube DNS & Hosts Setup](https://minikube.sigs.k8s.io/docs/handbook/addons/ingress-dns/)
- [Kubernetes Minikube Start](https://minikube.sigs.k8s.io/docs/start/)

***

### 4. **Run the Redis**
```bash
docker pull redis
docker run --name redis-container -p 6379:6379 -d redis
pip install redis```
```

### 5. **Run the Flask app**
```bash
docker compose down

docker compose up --build

```