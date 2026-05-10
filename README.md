# Kubernetes Workload Restart Debugger CLI

A portfolio project that diagnoses common Kubernetes workload restart causes from pod status, container state, and events.

## Why this project

This project matches infrastructure/backend roles that ask for Linux, Git, Docker, Kubernetes, debugging, and end-to-end validation. It answers the practical question:

> Why did this workload restart?

## Features

- Detects non-zero pod restart counts
- Flags `CrashLoopBackOff`, `ImagePullBackOff`, `ErrImagePull`, and `RunContainerError`
- Explains `OOMKilled` and non-zero process exit codes
- Reads Kubernetes warning events such as `BackOff` and `Unhealthy`
- Works with a real cluster through `kubectl`
- Also works offline with saved JSON fixtures

## Run with sample data

```bash
python kubedebug.py --pod-json examples/oomkilled-pod.json --events-json examples/events.json
```

## Run against a real cluster

```bash
python kubedebug.py --namespace default --pod api-worker-7d9f
```

## Reproduce failures in Kind or Minikube

Create a local cluster first:

```bash
kind create cluster
```

Apply one failure scenario:

```bash
kubectl apply -f manifests/crashloop.yaml
kubectl apply -f manifests/imagepull.yaml
kubectl apply -f manifests/probe-failure.yaml
```

Find the pod name:

```bash
kubectl get pods
```

Run the debugger:

```bash
python kubedebug.py --pod POD_NAME
```

Capture evidence for your GitHub README:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/capture_pod_debug.ps1 -PodName POD_NAME
```

Apply the healthy example after testing:

```bash
kubectl apply -f manifests/fixed-web.yaml
kubectl rollout status deployment/fixed-web-demo
```

## Tests

```bash
python -m unittest discover -s tests
```

## Example output

```text
Kubernetes Restart Debugger Report
====================================
1. [WARNING] api-worker restarted 3 time(s)
2. [ERROR] api-worker is waiting: CrashLoopBackOff
3. [ERROR] api-worker terminated: OOMKilled
4. [WARNING] Event warning: BackOff
5. [WARNING] Event warning: Unhealthy
```

## Validation story for interviews

1. Reproduce a failure in Kind or Minikube.
2. Capture pod status with `kubectl get pod POD_NAME -o json`.
3. Capture events with `kubectl get events -o json`.
4. Run this CLI and inspect the recommendations.
5. Fix the manifest, image, memory limit, or probe.
6. Redeploy and confirm the pod becomes healthy.

## Resume bullet

Built a Python CLI to diagnose Kubernetes workload restarts by inspecting pod restart counts, container states, pod events, `CrashLoopBackOff`, `ImagePullBackOff`, `OOMKilled`, and failed readiness/liveness probes.
