# 14 — Advanced Internals: etcd, CRDs, Operators, Service Mesh

Ye file thoda deep-dive hai — samajhna zaroori hai kyunki **Kubeflow,
KServe, Seldon, ArgoCD jaise saare ML platforms isi foundation pe bane
hain.** Agar ye samajh gaye, to koi bhi naya "K8s-native ML tool" dekhkar
darr nahi lagega — pattern hamesha same hota hai.

---

## etcd Deep Dive

etcd ek **distributed key-value store** hai jo **Raft consensus algorithm**
use karta hai. Matlab:

```
etcd cluster mein usually 3 ya 5 nodes hote hain (odd number kyun?
taaki "majority vote" clearly decide ho sake — split na ho)

Write request aati hai
     │
Leader node isse "propose" karta hai baaki nodes ko
     │
Majority (jaise 2 out of 3) "acknowledge" karte hain
     │
Tabhi write "committed" mana jaata hai — confirm response client ko
```

**Iska matlab:** agar 1 etcd node down ho jaaye (3-node setup mein),
cluster **still kaam karega** (2 out of 3 majority hai). Lekin agar 2
down ho jayein — cluster **read-only ho jaata hai ya completely ruk
jaata hai** (majority nahi bacha). Isliye production mein:

- etcd ka **regular backup** lena critical hai (`etcdctl snapshot save`)
- etcd ko fast disk (SSD) chahiye — Raft ke commits disk pe fsync hote hain
- Bahut bada cluster (jaise 5000+ nodes/pods) etcd pe load daal sakta
  hai — isliye "etcd size" production Kubernetes clusters ka ek
  monitoring metric hota hai

**Disaster scenario:** etcd data loss = poora cluster state gaya
(kaunse Deployments the, kaunse Secrets, sab). Ye equivalent hai
tumhare VM ka poora `/etc` aur database dono ek saath crash hone ke.

---

## API Machinery — Resources, Groups, Versions

Kubernetes API ek **REST API** hai jahan har object type ek "resource" hai:

```
/api/v1/namespaces/default/pods              → core resources
/apis/apps/v1/namespaces/default/deployments  → "apps" group
/apis/batch/v1/namespaces/default/jobs        → "batch" group
```

Ye grouping isliye hai taaki Kubernetes **naye resource types add kar
sake bina purane ko tode** — versioning (`v1`, `v1beta1`) bhi isi liye
hai, taaki APIs gradually evolve ho sakein.

### Watch + Informer Pattern (Controllers Ka Core)

Pichhle file mein humne watch dekha tha. Real-world controllers
(client-go library, Python mein `kopf`) is pattern ko follow karte hain:

```python
# Conceptual — kaise ek controller likha jaata hai
class InferenceServiceController:
    def __init__(self, api_client):
        self.informer = Informer(api_client, resource="inferenceservices")
        self.informer.on_add(self.handle_add)
        self.informer.on_update(self.handle_update)
        self.informer.on_delete(self.handle_delete)

    def handle_add(self, obj):
        desired = obj.spec               # "InferenceService chahiye X model ke saath"
        # Actual Kubernetes resources banao: Deployment, Service, etc.
        self.reconcile(obj)

    def reconcile(self, obj):
        # Desired vs Actual match karne ki koshish — idempotent hona chahiye
        # (baar baar chalne pe bhi same result aana chahiye)
        ...

    def run(self):
        self.informer.start()   # background watch loop shuru
        while True:
            self.work_queue.process_next()   # events queue se process karo
```

Informer internally ek **local cache** rakhta hai (List + Watch) taaki
controller baar baar API server ko na maare — pehle ek baar poora list
le liya, phir sirf incremental changes (watch) sunta rehta hai.

---

## Custom Resource Definitions (CRD) — Kubernetes Ko Extend Karna

By default Kubernetes ko sirf Pod, Deployment, Service jaise built-in
types pata hain. **CRD se tum apna khud ka resource type bana sakte ho.**

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: inferenceservices.serving.example.com
spec:
  group: serving.example.com
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                modelUri: { type: string }
                minReplicas: { type: integer }
                maxReplicas: { type: integer }
  scope: Namespaced
  names:
    plural: inferenceservices
    singular: inferenceservice
    kind: InferenceService
```

Ab tum ek naya "object type" use kar sakte ho — bilkul Deployment ki
tarah:

```yaml
apiVersion: serving.example.com/v1
kind: InferenceService
metadata:
  name: sentiment-model
spec:
  modelUri: "s3://my-bucket/models/sentiment-v2"
  minReplicas: 2
  maxReplicas: 10
```

Lekin **CRD sirf ek "schema declaration" hai** — koi behavior nahi.
`kubectl apply` karke ye object etcd mein save ho jaayega, lekin koi
actual Pod nahi banega jab tak koi controller isko dekh kar react na kare.

**Yahi wo missing piece hai jo Operator deta hai.**

---

## Operator Pattern — CRD + Controller = Automation

```
Operator = CRD (naya resource type)  +  Custom Controller (jo isko watch
                                          karke reconcile kare)

           = "Domain-specific automation ka encoded operational knowledge"
```

**Real example — KServe** (popular ML serving platform) exactly isi
tarah kaam karta hai:

```
Tum banate ho:
  kind: InferenceService
  spec:
    modelUri: s3://bucket/model
    predictor: { minReplicas: 1, maxReplicas: 5 }

KServe ka Operator (controller) ye dekh kar automatically banata hai:
  ✓ Deployment (model server ke pods)
  ✓ Service (stable networking)
  ✓ HPA (autoscaling rules)
  ✓ Ingress/VirtualService (external access + canary routing)
  ✓ ConfigMaps (model config)

Tumhe in sab ko manually likhne ki zaroorat nahi — Operator ka encoded
"knowledge" hai ki ek production-grade model server banane ke liye
kya kya chahiye.
```

**Yahi pattern samajh lo to har naya K8s-native ML tool aasan lagega:**
Kubeflow Pipelines (`Workflow` CRD), Argo CD (`Application` CRD),
cert-manager (`Certificate` CRD) — sab isi Operator pattern pe bane hain.

```
        Tum ek simple YAML likhte ho (high-level intent)
                        │
              Operator ye dekh raha hai (watch)
                        │
        Operator complex low-level resources bana deta hai
        (Deployments, Services, ConfigMaps, HPA, ...)
                        │
        Aur hamesha reconcile karta rehta hai desired == actual
```

---

## Admission Controllers — Gatekeeper Before etcd

Request apiserver tak pahunchne ke baad, etcd mein save hone se **pehle**
ek aur checkpoint hai — **Admission Controllers.**

```
kubectl apply
     │
Authentication (kaun ho tum?)
     │
Authorization / RBAC (tumhe permission hai?)
     │
Admission Controllers  ← YAHAN
   ├── Mutating   (request ko modify kar sakte hain — jaise default values add karna)
   └── Validating (request ko reject kar sakte hain agar rules break ho rahe hon)
     │
etcd mein save
```

**Real MLOps use case:** ek Validating Webhook jo enforce kare —
"koi bhi Pod jo `nvidia.com/gpu` request kare, uska ek `limits` bhi
zaroor set ho" (taaki GPU resources kabhi bina limit ke over-consume
na hon):

```python
# Conceptual admission webhook logic (Python, simplified)
def validate_pod(request):
    pod = request.object
    for container in pod.spec.containers:
        gpu_request = container.resources.requests.get("nvidia.com/gpu")
        gpu_limit = container.resources.limits.get("nvidia.com/gpu")
        if gpu_request and not gpu_limit:
            return reject("GPU requests must also set limits")
    return allow()
```

Tools jaise **OPA Gatekeeper** ya **Kyverno** isi pattern se cluster-wide
policies enforce karte hain (jaise "sab images ek trusted registry se
hi aayenge", "har Pod ka resource limit set hona chahiye").

---

## Scheduler Extension Points — Batch ML Workloads Ke Liye

Default scheduler ek Pod ko ek time pe schedule karta hai. Lekin ML
training jobs ko often **"sab ya kuch nahi" (gang scheduling)** chahiye
hota hai — jaise ek distributed training job jisme 8 GPU pods **saath
mein** schedule hone chahiye, warna kuch pods start ho jayein aur baaki
resource na milne se stuck rahein — training deadlock.

Iske liye specialized schedulers use hote hain:
- **Volcano** — batch/gang scheduling, ML/HPC workloads ke liye designed
- **Kueue** — job queueing aur quota management ML teams ke liye

```
Normal scheduler:  Pod-by-pod decide karta hai
Gang scheduler:    "Saare 8 pods ek saath fit honge tabhi kisi ko bhi
                     schedule karo, warna sabko wait karao"
```

---

## Service Mesh — Istio Ka Ek Chhota Sa Jhalak

Jaise microservices badhte hain, kuch aur cheezein manually manage
karna mushkil ho jaata hai: **mTLS (service-to-service encryption),
retries, circuit breaking, fine-grained traffic splitting.** Service
Mesh (Istio, Linkerd) ye sab **application code chhue bina** deta hai
— har Pod ke saath ek "sidecar proxy" container inject karke.

```
              ┌─────────────────────────┐
              │          Pod              │
              │  ┌───────┐  ┌──────────┐ │
   Traffic →  │  │ Envoy  │→ │   Your    │ │
              │  │(sidecar)│  │Application│ │
              │  └───────┘  └──────────┘ │
              └─────────────────────────┘

  Saara network traffic sidecar se hoke guzarta hai —
  encryption, retries, metrics — sab yahan handle hota hai,
  tumhara app code isse bilkul unaware rehta hai.
```

**LLMOps use case — canary rollout for a new model version:**

```yaml
# Istio VirtualService — 90% traffic v1 ko, 10% naye v2 model ko
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: llm-inference
spec:
  hosts: ["llm-inference"]
  http:
    - route:
        - destination:
            host: llm-inference
            subset: v1
          weight: 90
        - destination:
            host: llm-inference
            subset: v2
          weight: 10
```

Isse tum naya model version safely test kar sakte ho real traffic ke
chhote hisse pe, bina poora traffic risk mein daale.

---

## Multi-Cluster — Ek Nazar

Bahut badi companies ek se zyada clusters chalate hain (region-wise,
ya dev/staging/prod alag clusters), aur inko coordinate karne ke liye:

- **Cluster API** — clusters ko khud Kubernetes-style manage karna
- **Federation / Karmada** — ek Deployment ko multiple clusters mein
  apply karna
- **GitOps (ArgoCD)** — same Git repo se multiple clusters sync karna
  (isko agli file mein detail se dekhenge)

Chhoti/medium teams ke liye ye zaroorat kam hoti hai — single cluster
with multiple namespaces (dev/staging/prod) usually kaafi hota hai.

---

## Quick Recap

```
etcd            → Raft-based distributed store, poori state ka source of truth
                   (majority-based consistency, backup critical hai)
API Machinery    → REST resources + watch/informer pattern controllers ka base
CRD              → Naya custom resource type declare karna (sirf schema)
Operator         → CRD + Controller = automation (KServe, Kubeflow, ArgoCD
                   isi pattern pe bane hain)
Admission
  Controllers    → Gatekeeper before etcd — validate/mutate requests
Gang Scheduling  → Distributed training jobs ke liye "sab ya kuch nahi"
Service Mesh     → Sidecar proxy se mTLS, retries, traffic splitting
                   (canary model rollouts ke liye useful)
```

Agla file (`15_k8s_mlops_llmops.md`) mein — ye sab concepts ko jodkar
dekhenge ek real MLOps/LLMops platform kaise banta hai: GPU scheduling,
training pipelines, model serving, aur GitOps deployment.
