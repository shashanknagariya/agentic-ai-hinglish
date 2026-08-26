# 12 — Scaling aur Scheduling

## Resource Requests aur Limits — Pehle Ye Samjho

Har container ke liye batana padta hai "isko kitna CPU/memory chahiye"
aur "max kitna use kar sakta hai."

```yaml
resources:
  requests:            # "Mujhe GUARANTEED itna chahiye"
    cpu: "500m"          # 0.5 CPU core
    memory: "1Gi"
  limits:               # "Isse zyada kabhi use nahi karne dena"
    cpu: "1"
    memory: "2Gi"
```

**Scheduler `requests` dekhkar decide karta hai** kaunse Node pe Pod
fit hoga (jaise Tetris — Node ki total capacity mein se already-used
resources minus karke dekhta hai kahan jagah hai).

`limits` cross karne pe kya hota hai:
```
CPU limit cross         → Throttle ho jaata hai (slow, lekin marta nahi)
Memory limit cross      → Container KILL ho jaata hai (OOMKilled)
```

**LLM inference workload ke liye ye critical hai** — agar tumne memory
limit kam rakha aur model load hone mein zyada RAM lagta hai, Pod
crash-loop karega. GPU workloads mein isi tarah `nvidia.com/gpu: 1`
jaisa resource bhi request karte hain (isko MLOps file mein detail
se dekhenge).

**QoS Classes** — Kubernetes har Pod ko ek priority class deta hai
based on requests/limits:

| Class | Condition | Matlab |
|---|---|---|
| `Guaranteed` | requests == limits (dono set) | Node resource crunch mein sabse last evict hota hai |
| `Burstable` | requests set, limits zyada ya unset | Beech ka priority |
| `BestEffort` | kuch bhi set nahi | Sabse pehle evict hota hai jab Node pe pressure aaye |

Production ML serving pods ke liye usually `Guaranteed` ya `Burstable`
recommend hota hai — taaki resource pressure mein tumhara inference
service sabse pehle na maara jaaye.

---

## Horizontal Pod Autoscaler (HPA)

Traffic badhne pe replicas apne aap badhana:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: sentiment-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sentiment-api
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70    # average CPU 70% cross kare to scale up
```

```
Flow:
  metrics-server → CPU usage collect karta hai har pod ka
       │
  HPA controller → har 15s check karta hai: avg CPU > 70%?
       │
  Haan → replicas badhao (2 → 5 → 10 ... max 20 tak)
  Traffic kam → replicas wapas ghatao (min 2 tak)
```

**LLM/ML workloads ke liye limitation:** CPU utilization ek acha
signal nahi hota LLM inference ke liye — asli bottleneck **GPU
utilization**, **request queue length**, ya **tokens/sec** hota hai.
Iske liye custom metrics chahiye (Prometheus Adapter ya **KEDA** —
ye detail mein MLOps file mein cover karenge).

---

## Vertical Pod Autoscaler (VPA) — Ek Line Mein

HPA replicas badhata hai (horizontal), VPA **ek Pod ke resource
requests/limits ko khud adjust karta hai** (vertical) based on actual
usage history. Training jobs ke liye useful hai jahan replicas ka
concept nahi hota (ek hi Pod chal raha hai) lekin usko sahi CPU/memory
chahiye.

---

## Cluster Autoscaler — Jab Nodes Hi Kam Pad Jayein

HPA replicas badha sakta hai, lekin agar existing Nodes mein jagah hi
nahi hai naye Pods ke liye? **Cluster Autoscaler** naye Nodes hi cloud
se provision kar deta hai.

```
Pod Pending hai (koi Node fit nahi ho raha)
        │
Cluster Autoscaler dekhta hai
        │
Cloud provider ko bolta hai: "1 naya Node spin up karo"
        │
Naya Node ready hote hi Pod schedule ho jaata hai
```

Modern alternative: **Karpenter** (AWS mein popular) — traditional
Cluster Autoscaler se zyada fast aur flexible, real-time mein sahi
instance type choose karta hai (jaise GPU-heavy training job ke liye
`p4d` instance provision karna, chhoti API ke liye chhota instance).

```
Autoscaling ka poora stack (top to bottom):

  HPA/KEDA         → "Pods ki count badhao"
  Cluster Autoscaler
   / Karpenter      → "Pods fit karne ke liye Nodes badhao"
  Cloud Provider    → Actual VM spin up karta hai
```

---

## Scheduling Control — Kaunsa Pod Kaunse Node Pe

### `nodeSelector` — Simplest Form

```yaml
spec:
  nodeSelector:
    disktype: ssd        # sirf "disktype=ssd" label wale nodes pe schedule ho
```

### Node Affinity — Zyada Flexible Rules

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: gpu-type
                operator: In
                values: ["a100", "h100"]   # sirf in GPU types wale node pe
```

### Taints aur Tolerations — GPU Nodes Ko "Reserve" Karna

Ye pattern **MLOps mein bahut common hai** — GPU nodes mehenge hote hain,
tum nahi chahte koi normal (non-GPU) workload galti se GPU node pe
schedule ho jaaye aur GPU waste ho.

```
Taint  = Node pe laga ek "board": "sirf special permission wale andar aayein"
Toleration = Pod ke paas wo "permission slip"
```

```bash
# GPU node ko taint lagao
kubectl taint nodes gpu-node-1 workload=gpu:NoSchedule
```

```yaml
# Sirf ye Pod is taint ko "tolerate" kar sakta hai
spec:
  tolerations:
    - key: "workload"
      operator: "Equal"
      value: "gpu"
      effect: "NoSchedule"
  nodeSelector:
    gpu-type: a100        # taint + affinity dono use karte hain saath mein
  containers:
    - name: llm-inference
      resources:
        limits:
          nvidia.com/gpu: 1
```

**Important:** Taint sirf "kaun andar nahi aa sakta" control karta hai
— ye guarantee nahi deta ki Pod GPU node pe hi jayega (agar taint na ho
to non-GPU pod bhi GPU node pe ja sakta hai). Isliye taint + affinity
dono saath use karte hain — taint "sabko roko" aur affinity "isko yahi
bhejo."

### Pod Priority aur Preemption

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority-inference
value: 1000000
---
spec:
  priorityClassName: high-priority-inference
```

Agar cluster full hai aur high-priority Pod ko jagah chahiye, Kubernetes
low-priority Pods ko **evict (preempt)** kar sakta hai unki jagah dene
ke liye. Production LLM serving ko high priority, background batch
training ko low priority dena common pattern hai.

### Pod Topology Spread — High Availability Ke Liye

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: llm-inference
```

Isse tumhare replicas alag-alag availability zones mein spread honge —
agar ek poora zone down ho jaaye (data center issue), baaki zones ke
replicas serve karte rahenge.

---

## Case Study — Diwali Sale Jaisa Traffic Spike

```
Scenario: Tumhara AI customer-support chatbot hai.
Normal din: 50 requests/min. Sale ke din: 5000 requests/min achanak.

Bina Kubernetes:
  - Manually notice karna padega traffic spike
  - Naya VM lagana, deploy karna, load balancer update — 30-60 min lag jayenge
  - Tab tak users ko "server busy" errors

Kubernetes ke saath:
  1. HPA dekhta hai CPU/queue-length spike hua
  2. Replicas 3 → 15 mein scale ho jaate hain (kuch second mein, agar
     nodes mein capacity hai)
  3. Agar nodes mein capacity nahi — Cluster Autoscaler/Karpenter naye
     nodes spin up karta hai (1-3 minute mein)
  4. Sale khatam, traffic normal → replicas wapas 3 pe scale down,
     extra nodes bhi remove — cost bhi bacha

Result: Zero manual intervention, downtime nahi, aur off-peak time
mein paisa bhi waste nahi hota.
```

---

## Quick Recap

```
requests/limits         → Kitna resource chahiye/max kitna, QoS decide karta hai
HPA                     → Traffic badhne pe replicas (Pods) badhao
VPA                     → Ek Pod ke resource requests khud tune karo
Cluster Autoscaler/
  Karpenter              → Nodes hi kam pad jayein to naye Nodes provision karo
nodeSelector/Affinity    → "Ye Pod isi tarah ke Node pe jaaye"
Taints/Tolerations       → "Special Nodes sirf special Pods ke liye reserve"
PriorityClass            → Zaroori Pods ko preference, jaroorat pe evict others
TopologySpread           → High availability — replicas alag zones mein
```

Agla file (`13_k8s_config_security.md`) mein — secrets (API keys)
safely kaise store/use karte hain, aur cluster ke andar "kaun kya kar
sakta hai" kaise control karte hain (RBAC).
