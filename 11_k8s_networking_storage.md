# 11 — Networking aur Storage

## Part A — Networking

### Problem Jo Solve Karni Hai

Pods baar-baar marte-jeete rehte hain (crash → naya pod → **naya IP**).
Agar tumhara frontend directly Pod IP se baat kare, to har restart pe
tumhe IP update karna padega. Bilkul waise jaise agar restaurant ka
counter number roz badalta rahe to customer confuse ho jaye.

**Kubernetes networking model ka golden rule:**
```
Har Pod ko ek unique IP milta hai (poore cluster mein).
Koi bhi Pod kisi bhi doosre Pod se seedha baat kar sakta hai —
bina NAT ke — jaise sab ek hi flat network pe hon.
```

Ye guarantee **CNI (Container Network Interface)** plugin deta hai —
jaise Calico, Cilium, Flannel. Kubernetes khud networking implement
nahi karta, ye plugins karte hain — tum install karte waqt inme se
ek choose karte ho.

---

### Service — Stable Address Ka Solution

Pod IP badalta rahta hai, isliye seedha usse baat nahi karte. Iske
upar ek **Service** banate hain — ek stable virtual IP + DNS name jo
hamesha sahi Pods tak route karta hai (label selector ke through).

```
        Client
          │
          ▼
   ┌──────────────┐
   │   Service     │   ← Stable IP + DNS name (sentiment-api-svc)
   │ (Load Balancer)│      Kabhi nahi badalta
   └──────┬───────┘
          │  (label selector: app=sentiment-api)
   ┌──────┼──────┬──────────┐
   ▼      ▼      ▼          ▼
 Pod A  Pod B  Pod C   (Pod D — naya, crash ke baad ban gaya)
 (IP1)  (IP2)  (IP3)    (IP4 — automatically add ho gaya)
```

### Service Types

| Type | Kya Karta Hai | Kab Use Karo |
|------|---------------|--------------|
| `ClusterIP` (default) | Sirf cluster ke andar accessible | Internal services — jaise vector-db, auth-service |
| `NodePort` | Har Node pe ek fixed port khol deta hai | Quick testing, chhote setups |
| `LoadBalancer` | Cloud provider se actual external LB provision karta hai | Production mein public-facing service |
| `ExternalName` | Kisi external DNS name ka alias | External API (jaise managed DB) ko internal name dena |

```yaml
apiVersion: v1
kind: Service
metadata:
  name: sentiment-api-svc
spec:
  type: LoadBalancer          # cloud pe actual public IP milega
  selector:
    app: sentiment-api
  ports:
    - port: 80
      targetPort: 8000
```

### Service Discovery — DNS Se

Kubernetes ke andar ek **CoreDNS** service chalti hai. Har Service
ko automatically ek DNS name milta hai:

```
<service-name>.<namespace>.svc.cluster.local

Example:
  sentiment-api-svc.default.svc.cluster.local
  # ya short form same namespace ke andar se:
  sentiment-api-svc
```

Isliye ek Pod se doosre Service ko call karna itna simple hota hai:

```python
# vector-db se baat karne ke liye, IP nahi, seedha naam use karo
import requests
response = requests.get("http://vector-db-svc:8080/search", ...)
# Kubernetes DNS resolve karke sahi Pod tak bhej dega
```

---

### Ingress — External Traffic Ka Traffic Cop

`LoadBalancer` type ka Service har baar ek naya cloud LB banata hai —
mehenga aur wasteful agar tumhare paas 10 microservices hain jinhe
sabko external access chahiye. **Ingress** isko solve karta hai — ek
hi entry point, jo path/domain ke hisaab se andar route karta hai.

```
                    Internet
                       │
                       ▼
              ┌─────────────────┐
              │  Ingress          │   (ek hi LoadBalancer/entry point)
              │  Controller       │   (jaise nginx-ingress)
              └────────┬─────────┘
         ┌─────────────┼─────────────┐
         │              │              │
   /api/sentiment  /api/chat     /api/embed
         │              │              │
         ▼              ▼              ▼
  sentiment-svc    chat-svc      embed-svc
```

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ml-platform-ingress
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  rules:
    - host: api.mycompany.com
      http:
        paths:
          - path: /sentiment
            pathType: Prefix
            backend:
              service:
                name: sentiment-api-svc
                port:
                  number: 80
          - path: /chat
            pathType: Prefix
            backend:
              service:
                name: llm-chat-svc
                port:
                  number: 80
```

**Note:** `Ingress` sirf ek "resource spec" hai (rules ka declaration) —
actual traffic route karne ke liye ek **Ingress Controller** chahiye
hota hai (jaise `nginx-ingress`, `traefik`) jo cluster mein alag se
deploy karna padta hai.

---

### NetworkPolicy — Kaun Kisse Baat Kar Sakta Hai

By default cluster ke andar **sab pods ek dusre se baat kar sakte hain**
(flat network, no restriction). Production mein ye risky hai — jaise
tumhara public-facing chat-api seedha internal training-data-store se
baat na kar paaye.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-allow-from-gateway
spec:
  podSelector:
    matchLabels:
      app: llm-inference        # is Pod ko protect kar rahe hain
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api-gateway   # sirf gateway se traffic allow
      ports:
        - port: 8000
```

Isse `llm-inference` pod sirf `api-gateway` label wale pods se traffic
accept karega — koi aur pod (chahe cluster ke andar ho) seedha usse
baat nahi kar payega. Ye zero-trust networking ka foundation hai.

---

## Part B — Storage

### Problem

Container ka filesystem **ephemeral** hota hai — container crash/restart
hua matlab uske andar likha data **gayab**. Ek Pod jismein model
checkpoint save ho raha ho, ya vector DB data ho — restart pe sab kho
dena disaster hoga.

### Volumes — Basic Solution

```yaml
spec:
  containers:
    - name: trainer
      image: trainer:v1
      volumeMounts:
        - name: checkpoint-storage
          mountPath: /checkpoints
  volumes:
    - name: checkpoint-storage
      emptyDir: {}     # Pod ke saath hi banta/mitता hai — bas restart survive karta hai
```

`emptyDir` sirf Pod ke lifetime tak data rakhta hai (container restart
survive karta hai, Pod delete hone pe data gaya). Real persistence
ke liye chahiye **PersistentVolume**.

### PV, PVC, StorageClass — Teeno Ka Relationship

```
StorageClass  →  "Kis type ka storage available hai" (SSD, HDD, cloud disk)
                  (Cluster admin define karta hai — jaise "fast-ssd")

PersistentVolume (PV)  →  Actual storage ka piece (jaise ek AWS EBS disk)
                            (StorageClass se dynamically provision hota hai)

PersistentVolumeClaim (PVC)  →  Tumhari "request": "mujhe 50GB fast-ssd chahiye"
                                  (Developer ye banate hain)
```

```
   Tum PVC banate ho: "50GB chahiye, fast-ssd class"
              │
              ▼
   Kubernetes StorageClass provisioner ko bolta hai
              │
              ▼
   Actual disk (PV) cloud pe ban jaata hai aur PVC se bind ho jaata hai
              │
              ▼
   Tum Pod mein PVC ko mount karte ho — jaise ek normal disk
```

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: model-checkpoints-pvc
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: training-job
spec:
  containers:
    - name: trainer
      image: trainer:v1
      volumeMounts:
        - name: checkpoints
          mountPath: /checkpoints
  volumes:
    - name: checkpoints
      persistentVolumeClaim:
        claimName: model-checkpoints-pvc
```

Ab Pod restart/reschedule ho bhi jaye, `/checkpoints` ka data **safe**
rehta hai — kyunki wo Pod ke bahar, actual disk pe hai.

### StatefulSet — Jab Pod Ki "Identity" Matter Kare

`Deployment` ke pods interchangeable hote hain — koi bhi Pod A ho ya B,
farak nahi padta. Lekin **databases, vector stores (Milvus/Qdrant),
message queues (Kafka)** jaise stateful apps ke liye har replica ki
apni identity aur apna dedicated storage chahiye hota hai.

```
Deployment:                          StatefulSet:
  pod-a7f9x                           vector-db-0   (fixed naam, fixed PVC)
  pod-b2k1p    ← random naam,          vector-db-1   (fixed naam, fixed PVC)
  pod-c9m4z       koi bhi PVC          vector-db-2   (fixed naam, fixed PVC)
                  share kar sakta hai
                                       Restart hone pe vector-db-1 hamesha
                                       apna hi PVC wapas milega, dusre ka nahi
```

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: vector-db
spec:
  serviceName: vector-db-svc
  replicas: 3
  selector:
    matchLabels:
      app: vector-db
  template:
    metadata:
      labels:
        app: vector-db
    spec:
      containers:
        - name: qdrant
          image: qdrant/qdrant:latest
          volumeMounts:
            - name: data
              mountPath: /qdrant/storage
  volumeClaimTemplates:            # har replica ke liye apna PVC auto-banega
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 50Gi
```

---

## Quick Recap

```
NETWORKING:
  Har Pod ko unique IP (CNI plugin deta hai)
  Service       → Stable address + load balancing (ClusterIP/NodePort/LoadBalancer)
  CoreDNS       → Service ko naam se access karna
  Ingress       → Ek entry point, path/domain-based routing
  NetworkPolicy → Kaun kisse baat kar sakta hai (zero-trust)

STORAGE:
  emptyDir      → Sirf Pod lifetime tak (restart survive, delete pe gaya)
  PV/PVC        → Actual persistent disk, Pod delete hone pe bhi safe
  StorageClass  → Kis type ka storage (dynamic provisioning)
  StatefulSet   → Jab har replica ki apni identity + dedicated storage ho
                  (databases, vector DBs, model registries)
```

Agla file (`12_k8s_scaling_scheduling.md`) mein — traffic badhne pe
automatically scale kaise hota hai, aur GPU jaise special resources
ko sahi jagah kaise schedule karte hain.
