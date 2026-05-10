import unittest

from kubedebug import analyze_pod


class AnalyzePodTests(unittest.TestCase):
    def test_detects_oomkilled_and_crashloop(self):
        pod = {
            "metadata": {"name": "api-worker"},
            "status": {
                "phase": "Running",
                "containerStatuses": [
                    {
                        "name": "api-worker",
                        "restartCount": 2,
                        "state": {"waiting": {"reason": "CrashLoopBackOff", "message": "back-off restarting"}},
                        "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                    }
                ],
            },
        }

        titles = [finding.title for finding in analyze_pod(pod)]

        self.assertTrue(any("restarted 2" in title for title in titles))
        self.assertTrue(any("CrashLoopBackOff" in title for title in titles))
        self.assertTrue(any("OOMKilled" in title for title in titles))

    def test_detects_probe_failure_from_events(self):
        pod = {"metadata": {"name": "web"}, "status": {"phase": "Running", "containerStatuses": []}}
        events = {"items": [{"type": "Warning", "reason": "Unhealthy", "message": "Readiness probe failed"}]}

        findings = analyze_pod(pod, events)

        self.assertTrue(any("Unhealthy" in finding.title for finding in findings))
        self.assertTrue(any("probe" in finding.recommendation.lower() for finding in findings))


if __name__ == "__main__":
    unittest.main()
