# 10 — Kubernetes Internal Architecture

Pichhle file mein humne dekha — pod delete kiya, naya khud ban gaya.
Ab andar jhaanktे hain — ye "khud ban gaya" hota kaise hai.

## Do Hisse — Control Plane aur Worker Nodes

```
┌─────────────────────────────────────────────────────────────────┐
│                        CONTROL PLANE                              │
│                    ("Head Office" — brain of cluster)             │
│                                                                     │
│   ┌──────────────┐  ┌─────────┐  ┌────────────────┐  ┌─────────┐ │
│   │ kube-apiserver│  │  etcd   │  │ kube-scheduler │  │controller│ │
│   │  (front desk) │  │(database│  │  (job assigner)│  │ manager  │ │
│   │               │  │of truth)│  │                │  │(watchers)│ │
│   └──────┬───────┘  └────┬────┘  └───────┬────────┘  └────┬─────┘ │
│          │               │                │                 │      │
└──────────┼───────────────┼────────────────┼─────────────────┼──────┘
           │               │                │                 │
           │ (sab yahan se guzarta hai — API server hi entry point hai)
           │
   ┌───────┴────────────────────────────────────────────────┐
   │                                                            │
┌──▼────────────────┐                              ┌──────────▼─────────┐
│      NODE 1          │                              │      NODE 2          │
│                       │                              │                      │
│  ┌────────────┐       │                              │  ┌────────────┐      │
│  │  kubelet    │       │                              │  │  kubelet    │      │
│  │ (node agent)│       │                              │  │ (node agent)│      │
│  └──────┬─────┘       │                              │  └──────┬─────┘      │
│         │              │                              │         │            │
│  ┌──────▼─────┐  ┌────────────┐                      │  ┌──────▼─────┐      │
│  │ container   │  │ kube-proxy  │                      │  │ container   │      │
│  │  runtime    │  │ (networking)│                      │  │  runtime    │      │
│  │(containerd) │  └────────────┘                      │  │(containerd) │      │
│  └──────┬─────┘                                        │  └──────┬─────┘      │
│         │                                               │         │            │
│    [Pod] [Pod]                                          │    [Pod] [Pod]       │
└───────────────────────────────────────────────────────┘└──────────────────────┘
```

---

## Control Plane Components — "Head Office"

### 1. `kube-apiserver` — Front Desk / Receptionist

Sab kuch isse hoke guzarta hai. `kubectl apply`, `kubectl get pods`, koi bhi
tool ya component — **sabka ek hi entry point hai: API server.**

```
kubectl apply -f deployment.yaml
        │
        ▼
   kube-apiserver  ← ye validate karta hai (RBAC check, schema check)
        │
        ▼
   etcd mein save karta hai "desired state"
```

API server **stateless** hota hai — khud kuch decide nahi karta, sirf
requests ko validate/authenticate/authorize karke etcd mein likhta ya
padhta hai, aur baaki components ko "kuch change hua hai" bataता hai
(watch mechanism se — isko aage detail mein dekhenge).

### 2. `etcd` — Cluster Ka Database (Source of Truth)

Ek **key-value store** hai jismein cluster ki **poori state** save hoti hai:
kaunse pods honi chahiye, kaunse Services hain, Secrets kya hain, sab kuch.

```
etcd mein kuch aisa data hota hai (conceptually):

/registry/deployments/default/sentiment-api  → { replicas: 3, image: v1, ... }
/registry/pods/default/sentiment-api-abc12   → { status: Running, node: node1 }
/registry/services/default/sentiment-api-svc → { selector: app=sentiment-api }
```

**Important:** etcd `apiserver` ke alawa kisi se direct baat nahi karta.
Ye distributed consensus (Raft algorithm) use karta hai — production mein
usually 3 ya 5 copies (odd number) chalti hain taaki agar ek down ho jaye
to majority se decision ho sake. **etcd corrupt/lost ho gaya matlab poora
cluster state gaya** — isliye etcd ka regular backup ekdum critical hai
production clusters mein.

### 3. `kube-scheduler` — Job Assigner

Jab koi naya Pod banta hai jiska koi Node assign nahi hai, scheduler
decide karta hai **"ye Pod kaunse Node pe chalega."**

```
Decision factors:
- Node ke paas enough CPU/memory hai? (resource requests)
- Node affinity/anti-affinity rules
- Taints/tolerations (jaise GPU nodes sirf GPU workloads ke liye)
- Pod ko doosre pods se door/paas rakhna hai? (spread/pack)
```

Scheduler khud Pod ko run nahi karta — sirf etcd mein likh deta hai
"ye Pod → Node2 pe jayega." Baaki kaam Node ka `kubelet` karega.

### 4. `kube-controller-manager` — Watchers/Reconcilers Ka Ghar

Ye ek binary hai jiske andar **bahut saare "controllers"** chalte hain —
har ek apna kaam dekhta hai:

| Controller | Kaam |
|---|---|
| Deployment Controller | Ensure kare desired replica count match ho |
| ReplicaSet Controller | Actual pods count manage kare |
| Node Controller | Node down hone pe uske pods reschedule kare |
| Job Controller | Batch jobs complete hone tak track kare |

**Ye sab ek hi pattern follow karte hain — Reconciliation Loop:**

```python
# Pseudocode — Deployment Controller ka core loop
while True:
    desired = get_desired_state_from_etcd()   # "3 replicas chahiye"
    actual  = get_actual_state_from_cluster()  # "abhi 2 chal rahe hain"

    if actual != desired:
        take_action_to_match(desired, actual)  # 1 naya pod banao

    sleep_briefly()  # infinite loop, hamesha chalta rehta hai
```

**Yahi wo mechanism hai jo pichhle file mein pod delete karne pe naya
pod bana diya tha.** Har controller apna resource type watch karta
rehta hai aur "desired vs actual" ka farak hamesha khatam karne ki
koshish karta hai. Isko **level-triggered reconciliation** bolte hain —
event miss ho bhi jaye to bhi agli baar loop chalega aur farak fix karega
(ye "at-least-eventually-consistent" design bahut robust hai).

### 5. `cloud-controller-manager`

Cloud-specific kaam handle karta hai — jaise AWS pe `LoadBalancer` type
Service banane pe actual AWS ELB provision karna, ya EBS volume attach
karna. On-prem/bare-metal cluster mein ye zyada relevant nahi hota.

---

## Worker Node Components — "Branch Ka Staff"

### 1. `kubelet` — Node Ka Agent

Har Node pe ek `kubelet` chalta hai. Iska kaam:

```
1. API server ko continuously poochta rehta hai:
   "Mere node pe kaunse pods chalne chahiye?"
2. Jo pod list milti hai, use container runtime ko bolta hai
   "in containers ko start karo"
3. Health checks (liveness/readiness probes) chalata hai
4. Pod ka status wapas API server ko report karta hai
```

`kubelet` hi wo component hai jo actually "kaam karwata hai" node pe —
scheduler sirf decide karta hai *kahan*, kubelet execute karta hai *kaise*.

### 2. Container Runtime — `containerd` / CRI-O

Ye actual container start/stop karta hai — Docker jaisa hi kaam, lekin
Kubernetes CRI (Container Runtime Interface) standard follow karta hai
taaki koi bhi compliant runtime plug-in ho sake.

### 3. `kube-proxy` — Networking Rules

Har Node pe chalta hai, network rules (iptables ya IPVS) maintain karta
hai taaki **Service** ka traffic sahi Pod tak pahunche — chahe wo Pod
kisi bhi Node pe ho. Isko detail mein networking file mein dekhenge.

---

## Poora Flow — `kubectl apply` Se Running Pod Tak

```
1. Tum:        kubectl apply -f deployment.yaml
                      │
2. kubectl:    YAML ko JSON mein convert karke API server ko bhejta hai
                      │
3. apiserver:  Authenticate + Authorize + Validate karta hai
                      │
4. apiserver:  Deployment object ko etcd mein save karta hai
                      │
5. Deployment
   Controller: "naya Deployment aaya hai" (watch se pata chala)
               ReplicaSet banata hai (replicas: 3)
                      │
6. ReplicaSet
   Controller: "3 Pods chahiye but 0 hain" → 3 Pod objects banata hai
               (abhi tak koi Node assign nahi — "Pending" state)
                      │
7. Scheduler:  Har Pending Pod ko dekhta hai, best Node choose karta hai,
               etcd mein likhta hai "Pod X → Node 2"
                      │
8. kubelet
   (Node 2):   Apne node ke liye naya Pod dikha, container runtime ko
               bolta hai "container start karo image sentiment-api:v1 se"
                      │
9. containerd: Image pull karta hai (agar local nahi hai), container
               start karta hai
                      │
10. kubelet:   Health check pass hone pe status "Running" API server ko
               report karta hai
                      │
11. tum:       kubectl get pods → "Running" dikhega
```

Poora ye process **kuch second** mein hota hai, aur ye pura tarika
**declarative** hai — tumne sirf "3 replicas chahiye" bola, poora chain
khud figure out karta hai kaise achieve karna hai. Ye imperative approach
(`docker run` manually) se fundamentally different hai.

---

## Watch Mechanism — Controllers Ko Kaise Pata Chalta Hai

Controllers baar-baar poll nahi karte "kuch naya hua kya?" — ye inefficient
hoga. Instead, API server ek **watch/streaming connection** support karta
hai (HTTP long-poll jaisa):

```python
# Conceptually — ek controller ka watch loop
watch_stream = apiserver.watch("deployments")

for event in watch_stream:      # event turant milta hai jab kuch change ho
    if event.type == "ADDED":
        handle_new_deployment(event.object)
    elif event.type == "MODIFIED":
        reconcile(event.object)
    elif event.type == "DELETED":
        cleanup(event.object)
```

Real controllers is pattern ko **Informers** (client-go library ka part)
ke through implement karte hain — jo ek local cache (in-memory) maintain
karte hain aur usse sync mein rakhte hain, taaki har controller baar-baar
API server ko na maare. Ye pattern important hai jab hum aage **Operators
aur CRDs** dekhenge (jo ML platforms jaise Kubeflow, KServe internally
isi tarah bane hote hain).

---

## Quick Recap

```
CONTROL PLANE (Head Office):
  kube-apiserver         → Sabka entry point, validate + etcd se talk
  etcd                   → Poori cluster state ka database
  kube-scheduler          → "Kaunse Node pe" decide karta hai
  kube-controller-manager → Desired vs Actual match karne wale loops

WORKER NODE (Branch):
  kubelet                → Node ka agent, containers chalata/report karta hai
  container runtime       → Actual container start/stop (containerd)
  kube-proxy              → Networking rules taaki Service traffic route ho

CORE PRINCIPLE:
  Declarative desired state + continuous reconciliation loops
  = self-healing, self-managing system
```

Agla file (`11_k8s_networking_storage.md`) mein — Pods ek dusre se baat
kaise karte hain, aur data kahan store hota hai jab Pod restart ho jaye.
