# 13 — Config, Secrets aur Security

## ConfigMap — Non-Sensitive Configuration

Tumhare app ka config (model name, batch size, feature flags) code se
alag rakhna chahiye — taaki config change karne ke liye image rebuild
na karna pade.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: llm-config
data:
  MODEL_NAME: "llama-3-8b-instruct"
  MAX_TOKENS: "2048"
  TEMPERATURE: "0.7"
```

```yaml
# Pod mein use karna — environment variables ki tarah
spec:
  containers:
    - name: llm-server
      envFrom:
        - configMapRef:
            name: llm-config
```

Ab `MODEL_NAME` badalna hai to sirf ConfigMap update karo aur Pods
restart karo (rolling restart) — Docker image touch nahi karna padta.

---

## Secret — Sensitive Data (API Keys, Passwords)

```
Galat tarika (jo VM pe hota tha):
  .env file mein OPENAI_API_KEY likh dena, code ke saath commit ho jaana

Kubernetes tarika:
  Secret object banao, base64 encode hota hai (encryption nahi, sirf
  encoding — production mein etcd encryption-at-rest bhi enable karo)
```

```bash
kubectl create secret generic llm-api-keys \
  --from-literal=OPENAI_API_KEY=sk-xxxxxxx \
  --from-literal=ANTHROPIC_API_KEY=sk-ant-xxxxxxx
```

```yaml
spec:
  containers:
    - name: llm-gateway
      envFrom:
        - secretRef:
            name: llm-api-keys
```

**Important gotchas:**
- Secret **base64-encoded hai, encrypted nahi** — jo bhi `kubectl get
  secret -o yaml` chala sakta hai wo decode kar sakta hai. Isliye RBAC
  se control karo kaun Secrets padh sakta hai.
- Production mein etcd ka **encryption at rest** enable karna chahiye.
- Bade orgs mein **External Secrets Operator** use hota hai jo actual
  secrets ko AWS Secrets Manager / HashiCorp Vault mein rakhta hai
  aur Kubernetes Secret sirf ek "pointer/sync" hota hai.

```
Production Pattern:

  Vault / AWS Secrets Manager  (asli secret yahan store hai)
              │
      External Secrets Operator  (sync karta hai)
              │
      Kubernetes Secret  (auto-generated, Pod use karta hai)
```

---

## RBAC — Role-Based Access Control

"Kaun kya kar sakta hai" cluster ke andar control karna.

```
User/ServiceAccount  →  bind hota hai  →  Role/ClusterRole
                                              │
                                    (defines: kaunse resources
                                     pe kya actions allowed hain)
```

**Role** — ek Namespace ke andar permissions:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: ml-team
  name: pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]     # sirf padh sakte, delete/create nahi
```

**RoleBinding** — kisko ye Role milega:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: data-scientists-can-read-pods
  namespace: ml-team
subjects:
  - kind: User
    name: shashank@company.com
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**ClusterRole/ClusterRoleBinding** — same concept, lekin poore cluster
ke liye (sab namespaces), ya cluster-level resources (Nodes, PVs) ke liye.

### ServiceAccount — Apps Ke Liye "Identity"

Insaan ke liye User hota hai, **apps/Pods ke liye ServiceAccount.**
Jab tumhara ML pipeline pod khud Kubernetes API ko call karta hai
(jaise Argo Workflows ek naya Job spawn kare), usko ek ServiceAccount
chahiye with sahi permissions.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: training-pipeline-sa
  namespace: ml-team
---
spec:                            # Pod spec mein
  serviceAccountName: training-pipeline-sa
  containers:
    - name: pipeline-runner
      image: pipeline-runner:v1
```

**Principle of Least Privilege:** har ServiceAccount ko sirf utni hi
permission do jitni zaroori hai. Jaise inference-serving Pod ko sirf
apne model artifacts read karne ki permission chahiye — usko Secrets
delete karne ki permission kabhi mat do.

---

## Pod Security — Container Ko Sandboxed Rakhna

```yaml
spec:
  securityContext:
    runAsNonRoot: true          # container root user se na chale
    runAsUser: 1000
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true    # container filesystem read-only
        capabilities:
          drop: ["ALL"]                  # koi extra Linux capability nahi
```

Ye best practice hai especially jab tum third-party/open-source model
serving images (HuggingFace, vLLM) use kar rahe ho — agar container
compromise ho bhi jaaye, ye settings blast radius kam kar dete hain.

**Pod Security Standards** (cluster-wide enforce karne ke liye) teen
levels define karta hai: `Privileged`, `Baseline`, `Restricted` — Namespace
level pe label lagakar enforce karte ho.

---

## Case Study — API Key Leak Se Bachna

```
Scenario: Tumhara RAG pipeline OpenAI + Pinecone dono use karta hai.

VM approach (risky):
  .env file → agar developer galti se `git add .` kare → API key GitHub
  pe leak → bots minutes mein scan karke use kar lete hain → bill $$$$

Kubernetes approach (safe):
  1. Secrets kabhi code repo mein nahi (Git mein sirf reference,
     jaise "secretName: openai-key" — actual value nahi)
  2. RBAC se sirf jaroori Pods/Users ko Secret access
  3. External Secrets Operator se Vault mein rotate karna easy —
     Pod restart hote hi naya key mil jaata hai, koi manual redeploy nahi
  4. Audit logs se pata chal sakta hai kisne kab Secret access kiya
```

---

## Quick Recap

```
ConfigMap    → Non-sensitive config (model name, params)
Secret       → Sensitive data (API keys) — base64 encoded, RBAC se protect karo
RBAC         → Role + RoleBinding = "kaun kya kar sakta hai"
ServiceAccount → Apps/Pods ki identity (User insaan ke liye, SA apps ke liye)
securityContext → Container ko sandboxed/restricted rakhna
External Secrets → Production mein Vault/Secrets Manager se sync
```

Agla file (`14_k8s_advanced_internals.md`) mein — etcd ke andar kya
hota hai, Custom Resources/Operators kaise ML platforms banate hain,
aur service mesh jaisi advanced cheezein.
