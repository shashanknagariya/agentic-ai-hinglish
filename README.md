# Agentic AI — Hinglish Tutorial

Ye ek complete tutorial hai Agentic AI ka — **Hinglish mein** (Hindi + English mix).
Bilkul basics se shuru karke A2A tak — sab kuch cover kiya hai.
Plus ek poora Kubernetes module (zero se advanced internals tak) MLOps/LLMops
engineer ke point of view se.

## Ye Tutorial Kis Ke Liye Hai?

- Jo log code jaante hain but AI agents mein naye hain
- Jo "magic" samajhna chahte hain — andar kya ho raha hai
- Jo desi analogies se better samajhte hain

## Contents

| File | Kya Cover Kiya |
|------|----------------|
| [01_basics.md](01_basics.md) | LLM kya hai, API kya hai, Agent kya hai |
| [02_tool_calling.md](02_tool_calling.md) | LLM tools "call" kaise karta hai |
| [03_agent_loop.md](03_agent_loop.md) | Agent loop scratch se, finish_reason bug |
| [04_multi_agent.md](04_multi_agent.md) | Pipeline vs True Orchestrator |
| [05_frameworks.md](05_frameworks.md) | Frameworks kyun exist karte hain |
| [06_mcp.md](06_mcp.md) | MCP — kya, kyun, kaise |
| [07_a2a.md](07_a2a.md) | A2A protocol — agents ek dusre se baat karna |
| [08_skills_memory.md](08_skills_memory.md) | Claude Code skills aur memory |

### Kubernetes for MLOps/LLMops — Zero to Advanced

| File | Kya Cover Kiya |
|------|----------------|
| [09_k8s_basics.md](09_k8s_basics.md) | VM se Kubernetes tak — Docker, Pod, Deployment, Service |
| [10_k8s_architecture.md](10_k8s_architecture.md) | Control plane aur Node internals, `kubectl apply` ka poora flow |
| [11_k8s_networking_storage.md](11_k8s_networking_storage.md) | Services, Ingress, DNS, NetworkPolicy, PV/PVC, StatefulSet |
| [12_k8s_scaling_scheduling.md](12_k8s_scaling_scheduling.md) | HPA/VPA, Cluster Autoscaler, taints/tolerations, priority |
| [13_k8s_config_security.md](13_k8s_config_security.md) | ConfigMap/Secret, RBAC, ServiceAccount, Pod security |
| [14_k8s_advanced_internals.md](14_k8s_advanced_internals.md) | etcd, CRDs, Operators, admission controllers, service mesh |
| [15_k8s_mlops_llmops.md](15_k8s_mlops_llmops.md) | GPU scheduling, Argo/Kubeflow, KServe/vLLM, KEDA, GitOps |
| [16_k8s_projects_case_studies.md](16_k8s_projects_case_studies.md) | Case study + 4 hands-on mini projects + kubectl cheat sheet |

## Quick Summary — Poori Journey

```
LLM                    =  Bahut padha likha banda
API                    =  Usse baat karne ka tarika
Tool                   =  Kaam karne ki ability
Agent                  =  LLM + Tools + Loop
Multi-Agent            =  Agent as Tool for another Agent
Framework              =  Boilerplate chhupa deta hai
MCP                    =  Tools ko standard tarike se share karna
A2A                    =  Agents ko standard tarike se connect karna
```

## Quick Summary — Kubernetes Journey

```
VM (single server)     =  Manual deploy, manual restart, manual scale
Docker                 =  Code + dependencies ek portable box mein
Kubernetes              =  Box-manager — auto-deploy, self-heal, auto-scale

Pod/Deployment/Service  =  Basic building blocks
Control Plane/Nodes     =  Cluster ka brain aur muscle
Networking/Storage       =  Pods baat kaise karte, data kaise persist hota
Scaling/Scheduling       =  Traffic/GPU ke hisaab se resources manage
Config/Security          =  Secrets, RBAC — safe multi-team cluster
CRD/Operator             =  Kubernetes ko extend karna (KServe, Kubeflow)
MLOps/LLMops on K8s      =  GPU scheduling + pipelines + model serving + GitOps
```

## Code Examples

Saare code examples `code/` folder mein hain.
