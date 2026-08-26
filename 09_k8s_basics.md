# 09 — Kubernetes Basics: VM Se Cluster Tak

## Tu Abhi Jahan Hai

Tune bataya — deployment ka tera current mental model ye hai:

```
1. VM kharido (EC2 / DigitalOcean / GCP VM)
2. Code zip karke bhejo ya git pull maaro
3. VM ke andar normal terminal mein run karo
   python app.py
4. VM ka public IP + port de do
5. Duniya access kare: http://12.34.56.78:8000
```

Ye bilkul sahi hai — aur **chhote scale pe ye perfectly chalta hai.**
Kubernetes samajhne ka sabse best tarika hai — pehle samjho ye approach
**kahan toot-ti hai** jab scale badhta hai. Kubernetes har toote hue
piece ko fix karne ke liye bana hai.

---

## Ek VM Ki Zindagi — Problems Jo Aati Hain

Socho tune ek FastAPI app deploy kiya hai jo ek ML model serve karta hai
(sentiment analysis, ya koi LLM wrapper). Single VM pe. Ab ye hota hai:

**Problem 1 — VM crash ho gaya**
```
Raat 2 baje VM ka RAM full ho gaya, process mar gaya.
Tumhara app down hai. Koi restart nahi karega — tab tak jab tak
tumhe pata na chale aur tum khud SSH karke `python app.py` na chalao.
```

**Problem 2 — Traffic badh gaya**
```
Product Hunt pe launch hua, traffic 10x ho gaya.
Ek VM CPU 100% pe hai, requests timeout ho rahi hain.
Solution: naya VM lo, code phir se deploy karo, load balancer lagao.
Sab manually.
```

**Problem 3 — Naya version deploy karna hai**
```
Tumne model update kiya (v2). Ab deploy kaise karoge?
SSH karo → purana process kill karo → naya code pull karo →
naya process start karo. Is beech mein app DOWN rehta hai
(kam se kam kuch second/minute).
```

**Problem 4 — Secrets aur config**
```
OPENAI_API_KEY kahan store karoge? .env file VM pe pada hai,
kisi ne galti se git push kar diya to leak ho gaya.
```

**Problem 5 — Multiple services**
```
Ab tumhare paas 5 microservices hain — auth, model-serving,
vector-db, queue-worker, frontend. Har ek alag VM pe?
Kaunsa kis IP pe hai, kaise track karoge? Ek dusre se baat
kaise karenge?
```

In saare problems ka pattern dekho — **sabka core issue ye hai ki
ek insaan (tum) manually bahut saare decisions le raha hai:**
kaunsa VM, kitne replicas, kya restart karna hai, traffic kahan bhejna hai.

**Kubernetes ka core idea:** tum sirf batao *"mujhe ye chahiye"* (desired state),
aur ek automated system khud figure out kare *"isko kaise achieve karna hai"*
aur hamesha usko maintain kare. Isko hum aage "reconciliation loop" bolenge.

---

## Container Kya Hota Hai? (Docker Recap)

Kubernetes se pehle Docker samajhna zaroori hai, kyunki Kubernetes
containers ko hi manage karta hai.

**Analogy — Tiffin Box:**

```
VM pe direct run karna     =  Ghar ki rasoi mein khana banake
                               dusre ke ghar le jaana
                               (unke bartan, unka gas — conflict ho sakta hai)

Container mein run karna   =  Apna khana apne tiffin box mein pack karna
                               (self-contained — kahin bhi le jao,
                               same taste milega)
```

Container = tumhara code + saari dependencies (Python version, libraries,
OS libs) — ek single package mein band, jo kisi bhi machine pe
**exactly same tarike se chalega.**

**Dockerfile — ek simple ML inference app ke liye:**

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY model/ ./model/

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
docker build -t sentiment-api:v1 .
docker run -p 8000:8000 sentiment-api:v1
```

Ab ye image (`sentiment-api:v1`) tum kisi bhi machine pe chala sakte ho —
laptop, VM, cloud — bina "mere machine pe to chal raha tha" wali problem ke.

**Lekin Docker akela solve nahi karta:**
- Agar container crash ho jaye, restart kaun karega?
- Agar 10 containers chalane hain across 5 machines, kaun track karega?
- Agar ek machine down ho jaye, uske containers dusri machine pe kaun bhejega?
- Load kaise balance hoga in containers ke beech?

**Yahi kaam Kubernetes karta hai — containers ka "manager".**

---

## Kubernetes Kya Hai — Restaurant Chain Analogy

Hamare tutorial mein already ek analogy hai: *API = waiter, LLM = kitchen
mein baitha padha likha banda.* Usi ko extend karte hain:

```
Ek Restaurant (Single VM)
    └── Ek Kitchen, ek Chef, fixed seats
        Agar chef bimar pade → restaurant band
        Agar bhीड़ badh jaye → tables kam pad jaate hain

Restaurant CHAIN (Kubernetes Cluster)
    └── Multiple branches (Nodes)
        └── Har branch mein multiple counters (Pods)
            └── Har counter pe ek chef serving (Container)

    Chain ka HEAD OFFICE (Control Plane) decide karta hai:
    - Kis branch mein kitne counters chahiye
    - Agar ek counter band ho jaye, turant naya khol do
    - Agar bhीड़ badh jaye ek branch mein, naye counters kholo
    - Customer ko batao kaunsa counter free hai (Service/Load Balancing)
```

**Formal definition:** Kubernetes (aka **K8s** — 8 letters "ubernete"
beech mein hai isliye) ek **container orchestration system** hai jo
automatically manage karta hai:

1. **Deployment** — containers ko machines pe chalana
2. **Scaling** — traffic ke hisaab se copies badhana/ghatana
3. **Self-healing** — crash hone pe automatically restart karna
4. **Load balancing** — traffic ko sahi jagah route karna
5. **Rolling updates** — bina downtime ke naya version deploy karna
6. **Config/Secret management** — centralized aur secure

---

## Core Building Blocks — Ek Nazar Mein

```
┌──────────────────────────────────────────────────────────┐
│                        CLUSTER                             │
│   (Poora Kubernetes "restaurant chain" — sab kuch andar)   │
│                                                              │
│   ┌────────────────────┐      ┌────────────────────┐      │
│   │      NODE 1          │      │      NODE 2          │      │
│   │  (ek physical/VM)    │      │  (ek physical/VM)    │      │
│   │                       │      │                       │      │
│   │  ┌───────┐ ┌───────┐ │      │  ┌───────┐            │      │
│   │  │ POD A │ │ POD B │ │      │  │ POD C │            │      │
│   │  │┌─────┐│ │┌─────┐│ │      │  │┌─────┐│            │      │
│   │  ││cont.││ ││cont.││ │      │  ││cont.││            │      │
│   │  │└─────┘│ │└─────┘│ │      │  │└─────┘│            │      │
│   │  └───────┘ └───────┘ │      │  └───────┘            │      │
│   └────────────────────┘      └────────────────────┘      │
└──────────────────────────────────────────────────────────┘
```

| Term | Kya Hai | Analogy |
|------|---------|---------|
| **Cluster** | Poora Kubernetes setup — control plane + nodes | Poori restaurant chain |
| **Node** | Ek machine (VM ya physical server) jo cluster ka part hai | Ek branch |
| **Pod** | Sabse chhoti deployable unit — ek ya ek se zyada containers ka group | Ek counter jismein 1-2 log kaam karte hain |
| **Container** | Actual running process (tumhara Docker image) | Chef |
| **Deployment** | "Mujhe iske X copies chahiye, hamesha running" ka declaration | Head office ka order: "har branch mein 3 counters khulein" |
| **ReplicaSet** | Deployment ke andar — ensure karta hai N pods hamesha chal rahe hain | Counter-count ka tracker |
| **Service** | Pods ko ek stable address/name dena, load balance karna | Restaurant ka ek hi phone number, chahe andar jo bhi counter free ho |
| **Namespace** | Cluster ke andar logical separation (dev/staging/prod) | Chain ke andar alag city/region ka grouping |

**Important — Pod vs Container:** Pod ek ya zyada containers ka wrapper hai
jo hamesha saath schedule hote hain, same network/IP share karte hain.
99% cases mein **ek Pod = ek container** hota hai (ML model serving app jaisa
simple case). Multi-container pods advanced pattern hai (sidecar — jaise
logging agent ya proxy container container ke saath).

---

## Hands-On — Apna Pehla Deployment

Local mein Kubernetes chalane ke liye `kind` (Kubernetes IN Docker) ya
`minikube` use karo:

```bash
# kind se ek local cluster bana lo
kind create cluster --name mlops-demo

# check karo cluster ban gaya
kubectl get nodes
```

**Deployment YAML — hamara sentiment-api app:**

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentiment-api
  labels:
    app: sentiment-api
spec:
  replicas: 3                      # 3 copies hamesha chalte rahenge
  selector:
    matchLabels:
      app: sentiment-api
  template:                        # ye template hai — isse pods banenge
    metadata:
      labels:
        app: sentiment-api
    spec:
      containers:
        - name: sentiment-api
          image: sentiment-api:v1
          ports:
            - containerPort: 8000
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**Service YAML — stable address dene ke liye:**

```yaml
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: sentiment-api-svc
spec:
  selector:
    app: sentiment-api        # in labels wale saare pods ko target karega
  ports:
    - port: 80
      targetPort: 8000
  type: ClusterIP             # abhi ke liye cluster ke andar hi accessible
```

```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

kubectl get pods              # 3 pods running dikhenge
kubectl get deployments       # desired vs current replicas
kubectl get services          # service ka cluster-internal IP
```

**Self-healing dekho live:**

```bash
kubectl get pods
# NAME                             READY   STATUS
# sentiment-api-7d9f8c9d8-abc12    1/1     Running

kubectl delete pod sentiment-api-7d9f8c9d8-abc12
# Pod delete ho gaya

kubectl get pods
# NAME                             READY   STATUS
# sentiment-api-7d9f8c9d8-xyz99    1/1     Running   ← NAYA POD AUTO BAN GAYA!
```

**Yahi hai Kubernetes ka magic** — tumne ek pod maara, Deployment controller ne
turant dekha "arre, mere paas 3 hone chahiye, ab 2 hain" aur khud naya
pod bana diya. Iske peeche ka mechanism (**reconciliation loop**) hum next
file mein dekhenge, jab architecture samjhenge.

---

## Quick Recap

```
VM approach:        Tum khud sab kuch manually karte ho
Docker:              Code ko ek portable box mein pack karna
Kubernetes:          Box-manager jo automatically deploy, heal, scale karta hai

Cluster    = Poora setup
Node       = Ek machine
Pod        = Chhoti unit (1 ya zyada containers)
Deployment = "N copies hamesha chahiye" ka declaration
Service    = Stable address + load balancing
Namespace  = Logical separation
```

Agla file (`10_k8s_architecture.md`) mein dekhenge — jab tum `kubectl apply`
karte ho, andar Kubernetes ke control plane mein actually hota kya hai.
