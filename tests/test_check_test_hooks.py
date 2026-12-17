import copy
import subprocess
import unittest

import yaml

from scripts.check_test_hooks import check, find_test_pods

CHART = "charts/web-tests"


def render(*values_files):
    cmd = ["helm", "template", "wt", CHART]
    for path in values_files:
        cmd += ["-f", path]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return find_test_pods(yaml.safe_load_all(out))


class RenderedChartTest(unittest.TestCase):
    def test_both_test_pods_are_rendered(self):
        self.assertEqual(len(render()), 2)

    def test_defaults_pass(self):
        for pod in render():
            self.assertEqual(check(pod), [])

    def test_env_values_pass(self):
        for env in ("dev", "prod"):
            for pod in render(f"{CHART}/values-{env}.yaml"):
                self.assertEqual(check(pod), [])


class RegressionTest(unittest.TestCase):
    def setUp(self):
        self.good = render()[0]

    def test_missing_delete_policy_reported(self):
        pod = copy.deepcopy(self.good)
        pod["metadata"]["annotations"]["helm.sh/hook-delete-policy"] = "hook-succeeded"
        self.assertTrue(any("before-hook-creation" in p for p in check(pod)))

    def test_restart_policy_reported(self):
        pod = copy.deepcopy(self.good)
        pod["spec"]["restartPolicy"] = "OnFailure"
        self.assertTrue(any("restartPolicy" in p for p in check(pod)))

    def test_missing_deadline_reported(self):
        pod = copy.deepcopy(self.good)
        del pod["spec"]["activeDeadlineSeconds"]
        self.assertTrue(any("activeDeadlineSeconds" in p for p in check(pod)))

    def test_latest_image_reported(self):
        pod = copy.deepcopy(self.good)
        pod["spec"]["containers"][0]["image"] = "busybox:latest"
        self.assertTrue(any("not pinned" in p for p in check(pod)))

    def test_untagged_image_reported(self):
        pod = copy.deepcopy(self.good)
        pod["spec"]["containers"][0]["image"] = "registry.example:5000/busybox"
        self.assertTrue(any("not pinned" in p for p in check(pod)))

    def test_writable_root_reported(self):
        pod = copy.deepcopy(self.good)
        pod["spec"]["containers"][0]["securityContext"]["readOnlyRootFilesystem"] = False
        self.assertTrue(any("read-only" in p for p in check(pod)))

    def test_find_test_pods_errors_without_one(self):
        with self.assertRaises(ValueError):
            find_test_pods([{"kind": "Pod", "metadata": {"name": "x"}}])


if __name__ == "__main__":
    unittest.main()
