#!/usr/bin/env python3
"""
kubedebug: a small Kubernetes workload restart debugger.

The CLI can either inspect a real cluster through kubectl or analyze saved JSON
fixtures. It focuses on the failure cases recruiters often ask about:
CrashLoopBackOff, ImagePullBackOff, OOMKilled, probe failures, and pod events.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from typing import Any


@dataclass
class Finding:
    severity: str
    title: str
    detail: str
    recommendation: str


def run_kubectl(args: list[str]) -> dict[str, Any]:
    command = ["kubectl", *args, "-o", "json"]
    completed = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(completed.stdout)


def load_json(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def container_statuses(pod: dict[str, Any]) -> list[dict[str, Any]]:
    status = pod.get("status", {})
    return status.get("containerStatuses", []) + status.get("initContainerStatuses", [])


def analyze_pod(pod: dict[str, Any], events: dict[str, Any] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    pod_name = pod.get("metadata", {}).get("name", "unknown-pod")
    phase = pod.get("status", {}).get("phase", "Unknown")

    for status in container_statuses(pod):
        name = status.get("name", "unknown-container")
        restart_count = status.get("restartCount", 0)
        state = status.get("state", {})
        last_state = status.get("lastState", {})
        waiting = state.get("waiting", {})
        terminated = state.get("terminated") or last_state.get("terminated", {})

        if restart_count:
            findings.append(
                Finding(
                    "warning",
                    f"{name} restarted {restart_count} time(s)",
                    f"Pod {pod_name} is in phase {phase}; restart count is non-zero.",
                    "Inspect previous logs with kubectl logs --previous and compare recent events.",
                )
            )

        if waiting:
            reason = waiting.get("reason", "Waiting")
            message = waiting.get("message", "No message reported by Kubernetes.")
            recommendation = "Check container logs and pod events."
            if reason in {"CrashLoopBackOff", "RunContainerError"}:
                recommendation = "Check application startup errors, env vars, secrets, config maps, and previous logs."
            elif reason in {"ImagePullBackOff", "ErrImagePull"}:
                recommendation = "Verify image name/tag, registry credentials, imagePullSecrets, and network access."
            findings.append(Finding("error", f"{name} is waiting: {reason}", message, recommendation))

        if terminated:
            reason = terminated.get("reason", "Terminated")
            exit_code = terminated.get("exitCode", "unknown")
            message = terminated.get("message", "")
            recommendation = "Use logs and exit code to trace the failing process."
            if reason == "OOMKilled" or exit_code == 137:
                recommendation = "Increase memory limits or reduce memory usage; inspect usage around restart time."
            elif exit_code not in (0, "0", "unknown"):
                recommendation = "Debug the process exit path and reproduce locally with the same env/config."
            findings.append(
                Finding(
                    "error" if reason == "OOMKilled" or exit_code not in (0, "0") else "info",
                    f"{name} terminated: {reason}",
                    f"Exit code: {exit_code}. {message}".strip(),
                    recommendation,
                )
            )

    event_findings = analyze_events(events or {})
    findings.extend(event_findings)

    if not findings:
        findings.append(
            Finding(
                "info",
                "No obvious restart root cause found",
                f"Pod {pod_name} is in phase {phase} and no restart-specific status was detected.",
                "Check deployment rollout history, node pressure, and application-level logs.",
            )
        )

    return findings


def analyze_events(events: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    for item in events.get("items", []):
        reason = item.get("reason", "")
        message = item.get("message", "")
        event_type = item.get("type", "Normal")
        if event_type != "Warning" and reason not in {"BackOff", "Unhealthy", "Failed", "FailedMount"}:
            continue

        recommendation = "Inspect the related pod, node, image, volume, or probe configuration."
        if reason == "BackOff":
            recommendation = "Check previous logs and container startup path; Kubernetes is delaying restarts."
        elif reason == "Unhealthy":
            recommendation = "Review liveness/readiness probe path, port, initialDelaySeconds, and timeoutSeconds."
        elif "pull" in message.lower() or "image" in message.lower():
            recommendation = "Validate image tag, registry access, and imagePullSecrets."

        findings.append(Finding("warning", f"Event warning: {reason}", message, recommendation))
    return findings


def print_report(findings: list[Finding]) -> None:
    print("Kubernetes Restart Debugger Report")
    print("=" * 36)
    for index, finding in enumerate(findings, start=1):
        print(f"{index}. [{finding.severity.upper()}] {finding.title}")
        print(f"   Detail: {finding.detail}")
        print(f"   Next step: {finding.recommendation}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose common Kubernetes pod restart causes.")
    parser.add_argument("--namespace", "-n", default="default", help="Kubernetes namespace")
    parser.add_argument("--pod", help="Pod name to inspect through kubectl")
    parser.add_argument("--pod-json", help="Path to saved kubectl get pod -o json output")
    parser.add_argument("--events-json", help="Path to saved kubectl get events -o json output")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.pod_json:
        pod = load_json(args.pod_json)
    elif args.pod:
        pod = run_kubectl(["get", "pod", args.pod, "-n", args.namespace])
    else:
        print("Provide --pod or --pod-json.", file=sys.stderr)
        return 2

    if args.events_json:
        events = load_json(args.events_json)
    elif args.pod:
        events = run_kubectl(["get", "events", "-n", args.namespace])
    else:
        events = {}

    print_report(analyze_pod(pod, events))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
