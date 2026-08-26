# 15 — Kubernetes for MLOps aur LLMOps

Ab tak jo bhi seekha — Pods, Services, Scaling, Security, Operators —
sab building blocks the. Is file mein dekhenge **ye sab kaise jud kar
ek real MLOps/LLMops platform banta hai**, aur MLOps/LLMops engineer
ke roz ke kaam mein Kubernetes kahan-kahan use hota hai.

```
MLOps/LLMops Engineer Ka Kubernetes Se Waasta:

  Data/Feature Pipeline  → Jobs, CronJobs
  Model Training          → Jobs + GPU scheduling + distributed training
  Pipeline Orchestration  → Argo Workflows / Kubeflow Pipelines
  Model Serving           → KServe / Seldon / BentoML / vLLM
  Autoscaling Inference   → HPA + KEDA (queue/GPU-based)
  CI/CD for Models         → GitOps (ArgoCD/Flux) + canary/blue-green
  Observability            → Prometheus, Grafana, logging, tracing
```

---

## 1. GPU Scheduling — Foundation of ML on K8s

GPU ek **special resource** hai jo Kubernetes ko by default nahi pata.
NVIDIA ka **device plugin** install karne ke baad, Nodes apni GPU
capacity advertise karte hain, aur tum Pod mein request kar sakte ho:

```yaml
spec:
  containers:
    - name: llm-inference
      image: vllm/vllm-openai:latest
      resources:
        limits:
          nvidia.com/gpu: 1        # exactly 1 GPU chahiye
```

**Important quirks jo normal CPU/memory se alag hain:**
- GPU **fractional request nahi ho sakti** by default (`0.5` GPU
  nahi maang sakte) — pura ek GPU ek Pod ko milta hai
- Isliye GPU **under-utilization** ek common problem hai (chhota
  model ek poora A100 le le)
- Solutions: **NVIDIA MIG** (ek physical GPU ko multiple isolated
  GPUs mein split karna), ya **time-slicing** (multiple pods ek GPU
  time-share karte hain — kam isolation, zyada density)

```
Taint + Toleration pattern (pichhle file se yaad karo):

  GPU Nodes  → tainted "workload=gpu:NoSchedule"
  LLM Pods   → toleration + nodeSelector "gpu-type: a100"

  Isse normal (non-GPU) workloads GPU nodes pe accidentally
  schedule nahi hote — mehenge GPU resources waste nahi hote.
```

---

## 2. Batch Training — Jobs aur CronJobs

`Deployment` "hamesha chalte raho" ke liye hai. Training ek **finite
task** hai — start hota hai, khatam hota hai. Iske liye `Job` use
karte hain:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: finetune-sentiment-model
spec:
  backoffLimit: 3          # 3 baar retry karega fail hone pe
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: trainer
          image: training-image:v3
          command: ["python", "train.py", "--epochs", "5"]
          resources:
            limits:
              nvidia.com/gpu: 2
          volumeMounts:
            - name: checkpoints
              mountPath: /checkpoints
      volumes:
        - name: checkpoints
          persistentVolumeClaim:
            claimName: model-checkpoints-pvc
```

```bash
kubectl apply -f finetune-job.yaml
kubectl logs -f job/finetune-sentiment-model    # training logs live dekho
kubectl get jobs                                 # Completed/Failed status
```

**Scheduled retraining — `CronJob`:**

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-retrain
spec:
  schedule: "0 2 * * *"      # roz raat 2 baje
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: retrainer
              image: training-image:latest
              command: ["python", "retrain_with_new_data.py"]
```

Ye pattern common hai jab tum production data se model ko regularly
retrain karte ho (jaise recommendation systems, fraud detection).

**Distributed training** (jaise multiple GPU nodes pe ek hi bade
model ka training split karna) ke liye `Kubeflow Training Operator`
use hota hai, jo `PyTorchJob`/`TFJob` jaise CRDs deta hai (Operator
pattern — pichhle file mein dekha) jo automatically multiple pods
(master + workers) coordinate karta hai.

---

## 3. Pipeline Orchestration — Argo Workflows

Real ML pipeline ek single script nahi hota — multiple steps hote
hain: data validation → preprocessing → training → evaluation →
model registry mein push. **Argo Workflows** (Kubernetes-native,
DAG-based) isko orchestrate karta hai.

```
        ┌──────────────┐
        │ data-validate │
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │  preprocess   │
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │    train      │
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │   evaluate    │──── accuracy < threshold? ────→ [STOP, alert]
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │ push-to-      │
        │ registry      │
        └──────────────┘
```

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Workflow
metadata:
  generateName: ml-pipeline-
spec:
  entrypoint: main
  templates:
    - name: main
      dag:
        tasks:
          - name: preprocess
            template: preprocess-step
          - name: train
            template: train-step
            dependencies: [preprocess]
          - name: evaluate
            template: evaluate-step
            dependencies: [train]
          - name: deploy
            template: deploy-step
            dependencies: [evaluate]
            when: "{{tasks.evaluate.outputs.result}} == pass"

    - name: preprocess-step
      container:
        image: pipeline-steps:v1
        command: [python, preprocess.py]
    - name: train-step
      container:
        image: pipeline-steps:v1
        command: [python, train.py]
        resources:
          limits: { nvidia.com/gpu: 1 }
    - name: evaluate-step
      container:
        image: pipeline-steps:v1
        command: [python, evaluate.py]
    - name: deploy-step
      container:
        image: pipeline-steps:v1
        command: [python, register_model.py]
```

**Har step ek alag Kubernetes Pod hai** — matlab har step apni
resources (GPU chahiye ya nahi), apna retry-policy, apna timeout
independently define kar sakta hai. **Kubeflow Pipelines** iske upar
ek layer hai jo Python SDK (`@dsl.pipeline`) deta hai isi tarah ke
DAGs banane ke liye, plus experiment tracking UI.

---

## 4. Model Serving — KServe / Seldon / BentoML / vLLM

### Simple Approach — Plain Deployment + Service

Chhote scale ke liye seedha ek FastAPI/vLLM server ko Deployment
banake serve kar sakte ho (jaisa `09_k8s_basics.md` mein dikhaya).

### Production Approach — KServe (Operator Pattern)

```yaml
apiVersion: serving.kserve.io/v1beta1
kind: InferenceService
metadata:
  name: sentiment-classifier
spec:
  predictor:
    minReplicas: 1
    maxReplicas: 10
    scaleTarget: 10          # concurrent requests per pod se autoscale
    model:
      modelFormat:
        name: sklearn
      storageUri: "s3://models/sentiment/v2"
  # Canary rollout - automatic traffic split
  predictor:
    canaryTrafficPercent: 10
```

KServe automatically deta hai:
- Autoscaling **scale-to-zero tak** (koi traffic nahi to 0 pods —
  cost-saving GPU workloads ke liye bahut valuable)
- Standard inference protocol (V2 Inference Protocol) — kisi bhi
  framework (sklearn, PyTorch, HuggingFace, Triton) ke liye same API
- Canary rollouts, request batching, explainability hooks

### LLM-Specific Serving — vLLM / TGI Production Stack

LLM serving normal ML serving se different hai — **continuous
batching, KV-cache management, streaming responses** jaisi cheezein
chahiye. Isliye specialized servers use hote hain:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vllm-llama3-server
spec:
  replicas: 2
  selector:
    matchLabels: { app: vllm-llama3 }
  template:
    metadata:
      labels: { app: vllm-llama3 }
    spec:
      tolerations:
        - key: workload
          operator: Equal
          value: gpu
          effect: NoSchedule
      containers:
        - name: vllm
          image: vllm/vllm-openai:latest
          args:
            - "--model=meta-llama/Meta-Llama-3-8B-Instruct"
            - "--tensor-parallel-size=1"
          resources:
            limits:
              nvidia.com/gpu: 1
              memory: "24Gi"
          ports:
            - containerPort: 8000
          readinessProbe:            # model load hone tak "not ready" rahe
            httpGet: { path: /health, port: 8000 }
            initialDelaySeconds: 60   # bade models load hone mein time lagta hai
            periodSeconds: 10
```

**Note on `readinessProbe`:** LLM model load hone mein 30-90 second
lag sakte hain (multi-GB weights). Agar readiness probe na lagayi
to Service traffic ek Pod ko bhej dega jo abhi model load hi kar
raha hai — request fail hoga. Ye ek bahut common LLMOps gotcha hai.

---

## 5. Autoscaling LLM Inference — HPA Ki Limitation, KEDA Ka Solution

CPU utilization LLM inference ke liye bekar signal hai — GPU-bound
workload mein CPU kam hi rehta hai chahe GPU 100% busy ho. Real signal
hona chahiye: **GPU utilization, request queue length, ya pending
requests count.**

**KEDA (Kubernetes Event-Driven Autoscaling)** custom event
sources (Prometheus metrics, queue length, Kafka lag) se scale karta
hai — aur **scale-to-zero** bhi support karta hai:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: llm-inference-scaler
spec:
  scaleTargetRef:
    name: vllm-llama3-server
  minReplicaCount: 0            # traffic na ho to 0 tak scale down
  maxReplicaCount: 8
  triggers:
    - type: prometheus
      metadata:
        serverAddress: http://prometheus:9090
        metricName: pending_requests
        query: sum(vllm_pending_requests)
        threshold: "5"           # 5 se zyada pending requests → scale up
```

```
Scenario: Internal company chatbot, sirf office hours mein use hota hai.

Bina scale-to-zero: 24/7 GPU pods chalte rehte — raat bhar paisa waste.
KEDA scale-to-zero: Raat mein 0 pods (koi GPU bill nahi).
                     Pehli request aane pe cold-start (model load, ~60s),
                     phir normal serving. Trade-off: latency vs cost.
```

---

## 6. GitOps — CI/CD for ML Models

Traditional CI/CD (push image → SSH → deploy) Kubernetes mein
**GitOps** pattern mein evolve hota hai — Git repo hi "source of
truth" hota hai desired cluster state ka.

```
Developer/Data Scientist                    Cluster
        │                                       │
   1. Model train ho gaya,                      │
      naya Docker image banaya (v3)             │
        │                                       │
   2. Git repo mein YAML update:                │
      "image: my-model:v3"                      │
      git push                                  │
        │                                       │
   3. ArgoCD/Flux (Operator, cluster ke andar) ──┤
      continuously Git repo watch karta hai      │
        │                                       │
   4. "Git mein v3 hai, cluster mein v2 chal    │
       raha hai — mismatch!" ─────────────────→ Deployment update
        │                                       │ (rolling update shuru)
   5. Auto-sync — bina manual kubectl apply ke  │
```

```yaml
# ArgoCD Application — "is Git path ko is cluster mein sync rakho"
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: sentiment-api
spec:
  source:
    repoURL: https://github.com/myorg/ml-deployments
    path: sentiment-api/production
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: ml-production
  syncPolicy:
    automated:
      prune: true       # Git se resource hataya to cluster se bhi hatao
      selfHeal: true     # koi manually cluster change kare to Git state pe wapas le aao
```

**Fayda:** poora deployment history Git commits mein hai (audit trail),
rollback matlab bas `git revert`, aur koi bhi manual `kubectl edit`
se drift ho jaaye to `selfHeal` automatically wapas Git state pe le
aata hai.

### Rollout Strategies — Zero Downtime Model Updates

| Strategy | Kaise Kaam Karta Hai | Kab Use Karo |
|---|---|---|
| **Rolling Update** (default) | Purane pods ko dheere-dheere naye se replace | Default choice, zyadatar cases |
| **Canary** | Chhota % traffic naye version ko, monitor karo, phir badhao | Naya model version risky lage |
| **Blue-Green** | Poora naya environment ready karo, ek switch se traffic move karo | Instant rollback chahiye ho |

```yaml
# Rolling update strategy config
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1     # ek time pe max 1 pod down ho sakta hai
      maxSurge: 1            # ek extra pod temporarily zyada ban sakta hai
```

---

## 7. Observability — Prometheus, Grafana, Logging

MLOps mein sirf "Pod Running hai" kaafi nahi — tumhe model-specific
metrics bhi chahiye: **latency, tokens/sec, GPU utilization, error
rate, request queue depth.**

```
                  ┌─────────────────┐
Pods expose       │   Prometheus      │   Scrapes metrics har Pod se
metrics endpoint →│   (time-series DB)│   (jaise /metrics endpoint)
(/metrics)         └────────┬─────────┘
                             │
                             ▼
                     ┌───────────────┐
                     │    Grafana      │  Dashboards: latency p99,
                     │  (visualization)│  GPU util, tokens/sec graphs
                     └───────────────┘

                  ┌─────────────────┐
Pods write logs → │  Fluentd/Loki    │  Centralized logs (Pod restart
(stdout/stderr)    │  (log aggregator)│  hone pe bhi purane logs safe)
                    └────────┬─────────┘
                             ▼
                     Kibana/Grafana se search/debug
```

```python
# App mein Prometheus metrics expose karna (Python example)
from prometheus_client import Counter, Histogram, start_http_server

REQUEST_COUNT = Counter("inference_requests_total", "Total requests")
LATENCY = Histogram("inference_latency_seconds", "Inference latency")

@app.post("/predict")
@LATENCY.time()
def predict(input: str):
    REQUEST_COUNT.inc()
    return model.predict(input)

start_http_server(9090)   # Prometheus is port ko scrape karega
```

Ye metrics hi wo signal hain jo aage KEDA autoscaling (Section 5) aur
alerting (jaise "p99 latency > 2s ho to PagerDuty alert") ke liye use
hote hain.

---

## Helm — Templating Taaki Copy-Paste Na Karna Pade

Har environment (dev/staging/prod) ke liye same YAML thoda different
values ke saath likhna painful hai. **Helm** ek package manager hai —
templates + values files.

```yaml
# templates/deployment.yaml (template)
spec:
  replicas: {{ .Values.replicaCount }}
  template:
    spec:
      containers:
        - image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          resources:
            limits:
              nvidia.com/gpu: {{ .Values.gpu.count }}
```

```yaml
# values-prod.yaml
replicaCount: 10
image:
  repository: myregistry/llm-server
  tag: v3
gpu:
  count: 1
```

```bash
helm install llm-server ./chart -f values-prod.yaml
helm upgrade llm-server ./chart -f values-prod.yaml --set image.tag=v4
```

Bahut se ML tools (KServe, Kubeflow, Prometheus) khud Helm charts ke
through hi install hote hain — isliye Helm basics jaanna zaroori hai.

---

## Poora LLMOps Platform — Ek Nazar Mein

```
┌─────────────────────────────────────────────────────────────────┐
│                         GitHub Repo                                │
│  (model code + K8s YAML/Helm charts)                               │
└──────────────────┬──────────────────────────────────────────────┘
                    │ push
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│  CI (GitHub Actions): test → build Docker image → push to registry │
└──────────────────┬──────────────────────────────────────────────┘
                    │ update image tag in Git
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│              ArgoCD (GitOps) — detects change, syncs                │
└──────────────────┬──────────────────────────────────────────────┘
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                    KUBERNETES CLUSTER                               │
│                                                                       │
│  ┌────────────┐  ┌───────────────┐  ┌────────────────────────┐   │
│  │Argo Workflow│  │ KServe/vLLM     │  │  KEDA + HPA              │   │
│  │(training     │  │ (model serving, │  │  (autoscale on traffic/  │   │
│  │ pipeline)    │  │  GPU nodes)     │  │   GPU/queue metrics)     │   │
│  └────────────┘  └───────────────┘  └────────────────────────┘   │
│                                                                       │
│  ┌────────────┐  ┌───────────────┐                                 │
│  │ Prometheus  │  │  Vault/Secrets │   (observability + security)   │
│  │ + Grafana   │  │  Operator      │                                 │
│  └────────────┘  └───────────────┘                                 │
└─────────────────────────────────────────────────────────────────┘
```

Ye poora diagram hi ek "MLOps/LLMops platform" ka real-world architecture
hota hai — aur har piece jo dikha, wo isi tutorial ki pichli files mein
cover ho chuka hai.

---

## Quick Recap

```
GPU Scheduling      → nvidia.com/gpu resource + taints/tolerations
Jobs/CronJobs        → Finite tasks — training, retraining
Argo Workflows/
  Kubeflow Pipelines → DAG-based ML pipeline orchestration
KServe/Seldon/vLLM   → Production model/LLM serving (Operator pattern)
KEDA                 → Event/metric-driven autoscaling, scale-to-zero
GitOps (ArgoCD/Flux) → Git = source of truth, auto-sync, easy rollback
Canary/Blue-Green    → Safe rollout strategies for new model versions
Prometheus/Grafana   → Metrics, dashboards, alerting
Helm                 → Templating for repeatable deployments
```

Agla file (`16_k8s_projects_case_studies.md`) mein — sab kuch practically
karke dekhenge: hands-on mini-projects aur ek poora case study jo
tumhare "single VM" starting point se leke full production LLMOps
setup tak journey dikhayega.
