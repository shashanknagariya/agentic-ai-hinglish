# 16 — Case Study aur Hands-On Mini Projects

Is file mein theory nahi, sirf **karke seekhna** hai. Pehle ek full
case study (tumhare VM-based mental model se production LLMOps tak ki
journey), phir 4 mini projects jo tum khud local machine pe (kind/minikube
se) try kar sakte ho.

---

## Case Study — "ChatSupport AI" Ki Journey

Ek fictional startup follow karte hain — poori journey mein dekhoge
konsa Kubernetes concept konsi problem solve karta hai.

### Stage 0 — Single VM (Jahan Tum Abhi Ho)

```
Setup: 1 EC2 VM, FastAPI app jo OpenAI API ko wrap karke customer
       support chatbot serve karta hai. git pull + python app.py.

Users: 50/day. Sab thik chal raha hai.
```

### Stage 1 — Traffic Badha, VM Crash

```
Problem: Product Hunt feature mila, 5000 users ek din mein.
         VM ka CPU/RAM maxed out, app crash, koi restart nahi
         kar raha 2 ghante tak (raat ka time tha).

Fix without K8s: Bada VM lo (vertical scaling) — lekin limit hai
                 (ek VM kitna bhi bada max ek point tak scale hota hai)
                 aur single point of failure abhi bhi hai.

Kubernetes concept jo help karta: Deployment (replicas: N) + Service
  → Multiple copies, ek crash ho to doosre serve karte rehte hain.
```

### Stage 2 — Manual Scaling Thak Gaya

```
Problem: Traffic din mein alag, raat mein alag. Manually replicas
         badhana/ghatana bhoolna, ya galat time pe karna.

Kubernetes concept jo help karta: HorizontalPodAutoscaler (HPA)
  → Apne aap replicas adjust, based on actual load.
```

### Stage 3 — Naya Model Version, Downtime Ka Darr

```
Problem: GPT wrapper se apna fine-tuned model launch karna hai.
         Deploy karte waqt agar sab pods ek saath restart ho jayein
         to downtime — users ko error dikhega.

Kubernetes concept jo help karta: Rolling Update (default Deployment
  strategy) — ek-ek pod karke replace, kabhi 0 pods available nahi.
  Phir aage Canary rollout jab confidence chahiye new model pe.
```

### Stage 4 — API Keys Leak, Security Incident

```
Problem: .env file wale purane habit se ek Secret galti se logs
         mein print ho gaya. Team ko realize hua secrets properly
         manage nahi ho rahe.

Kubernetes concept jo help karta: Kubernetes Secret + RBAC
  (kaun padh sakta hai control), aage External Secrets + Vault.
```

### Stage 5 — Apna Fine-Tuned LLM, GPU Chahiye

```
Problem: Ab company apna khud ka fine-tuned Llama model host karna
         chahti hai (cost aur data-privacy ke liye) — GPU chahiye,
         normal CPU se serve nahi hoga.

Kubernetes concept jo help karta: GPU node pool + taints/tolerations,
  vLLM Deployment, readinessProbe (model load time handle karna).
```

### Stage 6 — Raat Mein GPU Idle, Paisa Waste

```
Problem: Company office-hours mein zyada use hota hai chatbot,
         raat mein GPU pods idle baithe bill badha rahe hain.

Kubernetes concept jo help karta: KEDA scale-to-zero — raat mein
  0 replicas, pehli request pe cold start.
```

### Stage 7 — Multiple Models, Multiple Teams, Chaos

```
Problem: Ab 5 teams hain, har team apna model deploy kar rahi hai,
         kaun kya deploy kar raha hai track karna mushkil,
         galti se production mein direct kubectl edit ho jaata hai.

Kubernetes concept jo help karta: GitOps (ArgoCD) — Git hi source
  of truth, self-heal se manual drift automatically revert.
  Namespaces se team-wise isolation, RBAC se access control.
```

### Stage 8 — Full Production LLMOps Platform

```
Ab poora setup: Argo Workflows (retraining pipelines) → KServe
(model serving, autoscaling, canary) → Prometheus/Grafana
(observability) → ArgoCD (GitOps deployment) → sab ek hi
Kubernetes cluster pe, multiple namespaces mein organized.

Yahi journey hai jo har growing AI company follow karti hai —
aur ab tumhe pata hai har stage pe kaunsa Kubernetes tool/concept
kya problem solve karta hai.
```

---

## Mini Project 1 — Apna Pehla Model Deploy Karo (Local Cluster)

**Goal:** Ek simple sentiment analysis FastAPI app ko local Kubernetes
(`kind`) cluster pe deploy karna, self-healing dekhna.

```bash
# 1. Local cluster banao
kind create cluster --name mlops-lab

# 2. App folder structure
mkdir sentiment-app && cd sentiment-app
```

```python
# app.py
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Input(BaseModel):
    text: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/predict")
def predict(input: Input):
    # dummy logic — real project mein yahan actual model hoga
    positive_words = ["good", "great", "love", "awesome"]
    score = sum(w in input.text.lower() for w in positive_words)
    return {"sentiment": "positive" if score > 0 else "neutral"}
```

```dockerfile
# Dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN pip install fastapi uvicorn pydantic
COPY app.py .
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
# 3. Build aur kind cluster mein load karo (local registry ki zaroorat nahi)
docker build -t sentiment-app:v1 .
kind load docker-image sentiment-app:v1 --name mlops-lab
```

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentiment-app
spec:
  replicas: 3
  selector:
    matchLabels: { app: sentiment-app }
  template:
    metadata:
      labels: { app: sentiment-app }
    spec:
      containers:
        - name: sentiment-app
          image: sentiment-app:v1
          imagePullPolicy: Never    # local image use karo, registry se pull mat karo
          ports: [{ containerPort: 8000 }]
          readinessProbe:
            httpGet: { path: /health, port: 8000 }
            initialDelaySeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: sentiment-app-svc
spec:
  selector: { app: sentiment-app }
  ports: [{ port: 80, targetPort: 8000 }]
  type: ClusterIP
```

```bash
kubectl apply -f deployment.yaml
kubectl get pods -w                 # 3 pods Running dekho

# Test karne ke liye port-forward
kubectl port-forward svc/sentiment-app-svc 8080:80

curl -X POST localhost:8080/predict -H "Content-Type: application/json" \
  -d '{"text": "this is a great product"}'
# {"sentiment":"positive"}
```

**Self-healing verify karo:**
```bash
kubectl delete pod -l app=sentiment-app --field-selector status.phase=Running -l app=sentiment-app --wait=false
kubectl get pods -w    # dekho naya pod turant ban jaata hai
```

---

## Mini Project 2 — Autoscaling Dekhna (HPA Live)

**Goal:** Load daalke HPA ko real-time scale karte dekhna.

```bash
# metrics-server install karo (kind mein zaroori extra step)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
# kind ke liye insecure-tls flag add karna padta hai (self-signed certs)
kubectl patch deployment metrics-server -n kube-system --type='json' \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
```

```yaml
# hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: sentiment-app-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sentiment-app
  minReplicas: 1
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target: { type: Utilization, averageUtilization: 50 }
```

```bash
kubectl apply -f hpa.yaml

# Load generate karo (dusre terminal mein)
kubectl run load-generator --image=busybox --restart=Never -- \
  /bin/sh -c "while true; do wget -q -O- http://sentiment-app-svc/predict; done"

# Pehle terminal mein dekho
kubectl get hpa -w
# NAME                REFERENCE                  TARGETS   MINPODS   MAXPODS   REPLICAS
# sentiment-app-hpa   Deployment/sentiment-app   65%/50%   1         6         3
#  ... replicas badhte dikhenge jaise jaise CPU threshold cross hota hai
```

---

## Mini Project 3 — LLM Inference Server + GPU-Ready Config

**Goal:** Ek chhota LLM (ya CPU pe hi HuggingFace pipeline) serve karna,
GPU-scheduling pattern ko YAML mein practice karna (agar tumhare paas
GPU node nahi hai, ye YAML samajhne ke liye hai — comment out karke
CPU pe bhi chala sakte ho).

```python
# llm_server.py — chhota HuggingFace model, CPU pe bhi chal jayega
from fastapi import FastAPI
from transformers import pipeline

app = FastAPI()
generator = pipeline("text-generation", model="distilgpt2")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/generate")
def generate(prompt: str):
    result = generator(prompt, max_length=50, num_return_sequences=1)
    return {"text": result[0]["generated_text"]}
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: llm-server
spec:
  replicas: 1
  selector:
    matchLabels: { app: llm-server }
  template:
    metadata:
      labels: { app: llm-server }
    spec:
      # Production GPU cluster mein ye do lines uncomment karoge:
      # tolerations:
      #   - key: workload
      #     operator: Equal
      #     value: gpu
      #     effect: NoSchedule
      # nodeSelector:
      #   gpu-type: a100
      containers:
        - name: llm-server
          image: llm-server:v1
          imagePullPolicy: Never
          resources:
            requests: { memory: "1Gi", cpu: "500m" }
            limits: { memory: "2Gi", cpu: "1" }
            # GPU cluster mein: limits: { nvidia.com/gpu: 1 }
          readinessProbe:
            httpGet: { path: /health, port: 8000 }
            initialDelaySeconds: 30   # model load time — LLM ke liye zaroori
            periodSeconds: 5
          envFrom:
            - configMapRef:
                name: llm-config
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: llm-config
data:
  MAX_LENGTH: "50"
  MODEL_NAME: "distilgpt2"
```

**Yahan seekhne wali cheez:** `readinessProbe` ka `initialDelaySeconds`
kaafi rakha hai — bade LLMs load hone mein time lete hain, isse
Service traffic tabhi bhejega jab model actually ready ho.

---

## Mini Project 4 — Chhota GitOps Pipeline (Concept Walkthrough)

**Goal:** Samajhna ki GitOps pipeline practically kaise set hota hai
(local mein poora ArgoCD setup thoda heavy hai, isliye ye conceptual +
key commands wala walkthrough hai — apne cluster pe try kar sakte ho).

```bash
# 1. ArgoCD install karo apne cluster mein
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# 2. Ek Git repo banao jisme tumhare K8s YAMLs hon:
#    my-ml-deployments/
#      sentiment-app/
#        deployment.yaml
#        service.yaml
```

```yaml
# argocd-app.yaml — ArgoCD ko batao kya sync karna hai
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: sentiment-app
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/<your-username>/my-ml-deployments
    targetRevision: main
    path: sentiment-app
  destination:
    server: https://kubernetes.default.svc
    namespace: default
  syncPolicy:
    automated:
      selfHeal: true
      prune: true
```

```bash
kubectl apply -f argocd-app.yaml

# Ab test karo — Git mein replicas: 3 se 5 badal ke push karo
git commit -am "scale to 5 replicas" && git push

# ArgoCD kuch second/minute mein khud detect karke sync kar dega
kubectl get pods    # 5 pods dikhenge, bina tumne kubectl apply kiye
```

**Yahi flow production LLMOps teams follow karti hain** — data
scientist/ML engineer sirf Git mein commit karta hai, deployment
automatic hoti hai, aur rollback matlab bas `git revert`.

---

## kubectl Cheat Sheet

```bash
# Cluster info
kubectl cluster-info
kubectl get nodes

# Objects dekhna
kubectl get pods                       # current namespace ke pods
kubectl get pods -A                    # saare namespaces
kubectl get pods -o wide               # extra info (node, IP)
kubectl describe pod <name>            # detailed info + events (debugging ke liye #1 command)
kubectl get deployments
kubectl get services
kubectl get hpa

# Logs aur debugging
kubectl logs <pod-name>
kubectl logs -f <pod-name>              # live tail
kubectl logs <pod-name> -c <container>  # multi-container pod mein specific container
kubectl exec -it <pod-name> -- /bin/bash  # container ke andar shell

# Apply/Delete
kubectl apply -f file.yaml
kubectl delete -f file.yaml
kubectl delete pod <name>

# Scaling
kubectl scale deployment <name> --replicas=5

# Rollout
kubectl rollout status deployment/<name>
kubectl rollout history deployment/<name>
kubectl rollout undo deployment/<name>   # rollback pichhle version pe

# Port forwarding (local testing ke liye)
kubectl port-forward svc/<service-name> 8080:80

# Namespace
kubectl get namespaces
kubectl config set-context --current --namespace=ml-team

# Secrets/Config
kubectl create secret generic <name> --from-literal=KEY=value
kubectl get secret <name> -o jsonpath='{.data.KEY}' | base64 -d
```

---

## Final Glossary — Poori Journey Ek Nazar Mein

```
VM approach            = Manual sab kuch (SSH, restart, scale)
Docker                 = Code + dependencies ek portable box mein
Kubernetes              = Container-manager, self-healing, auto-scaling

Cluster                = Poora K8s setup
Node                    = Ek machine
Pod                     = Chhoti unit (container ka wrapper)
Deployment              = "N replicas hamesha chahiye" ka declaration
Service                 = Stable address + load balancing
Ingress                 = External traffic ka smart router
ConfigMap/Secret        = Config aur sensitive data alag se manage
PV/PVC                  = Persistent storage jo Pod restart survive kare
StatefulSet             = Stateful apps (DB, vector store) ke liye identity + storage
HPA/KEDA                = Autoscaling (CPU-based / event-metric-based)
Taints/Tolerations      = GPU nodes ko reserve karna
RBAC                    = Kaun kya kar sakta hai
CRD + Operator          = Kubernetes ko extend karna (KServe, Kubeflow isi pe bane)
Argo Workflows          = ML pipeline orchestration (DAG)
KServe/vLLM             = Model/LLM serving, production-grade
GitOps (ArgoCD)         = Git = source of truth, auto-sync, easy rollback
Prometheus/Grafana      = Metrics aur observability

CORE PRINCIPLE (yaad rakhna):
  "Tum DESIRED STATE batate ho, Kubernetes CONTINUOUSLY
   reconcile karke usko ACHIEVE aur MAINTAIN karta hai."
```

**Ab tum Kubernetes ke bare mein utna jaante ho jitna zyadatar
production MLOps/LLMops engineers jaante hain.** Agla step — inme se
kisi ek project ko apne khud ke real model ke saath try karo, ek
cloud managed cluster pe (GKE/EKS/AKS free tier), aur dheere-dheere
production-grade features (Ingress + TLS, monitoring, GitOps) add
karte jao. Yahi asli seekhne ka tarika hai — theory se practice tak.
