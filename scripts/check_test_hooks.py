"""Check that the helm test pods in a rendered chart are safe to leave in a release."""
import sys

import yaml

HOOK = "helm.sh/hook"
DELETE_POLICY = "helm.sh/hook-delete-policy"
REQUIRED_DELETE_POLICIES = {"before-hook-creation", "hook-succeeded"}


def find_test_pods(docs):
    pods = [
        doc
        for doc in docs
        if doc
        and doc.get("kind") == "Pod"
        and doc["metadata"].get("annotations", {}).get(HOOK) == "test"
    ]
    if not pods:
        raise ValueError("no helm test pods in the rendered manifests")
    return pods


def check(pod):
    problems = []
    name = pod["metadata"]["name"]
    spec = pod["spec"]

    policies = set(pod["metadata"]["annotations"].get(DELETE_POLICY, "").split(","))
    missing = REQUIRED_DELETE_POLICIES - policies
    if missing:
        problems.append(f"{name}: hook-delete-policy lacks {', '.join(sorted(missing))}")
    if spec.get("restartPolicy") != "Never":
        problems.append(f"{name}: restartPolicy must be Never, got {spec.get('restartPolicy')!r}")
    if not spec.get("activeDeadlineSeconds"):
        problems.append(f"{name}: activeDeadlineSeconds is not set, a hung test never ends")
    if spec.get("securityContext", {}).get("runAsNonRoot") is not True:
        problems.append(f"{name}: pod must run as non-root")

    for container in spec["containers"]:
        cname = container["name"]
        image = container["image"]
        if image.endswith(":latest") or ":" not in image.rsplit("/", 1)[-1]:
            problems.append(f"{name}/{cname}: image {image} is not pinned to a tag")
        limits = container.get("resources", {}).get("limits", {})
        if not {"cpu", "memory"} <= set(limits):
            problems.append(f"{name}/{cname}: cpu and memory limits are both required")
        sc = container.get("securityContext", {})
        if sc.get("readOnlyRootFilesystem") is not True:
            problems.append(f"{name}/{cname}: root filesystem must be read-only")
        if sc.get("allowPrivilegeEscalation") is not False:
            problems.append(f"{name}/{cname}: allowPrivilegeEscalation must be false")
        if sc.get("capabilities", {}).get("drop") != ["ALL"]:
            problems.append(f"{name}/{cname}: capabilities must drop ALL")
    return problems


def main(argv):
    if len(argv) != 2:
        print("usage: check_test_hooks.py <rendered.yaml>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as handle:
        pods = find_test_pods(yaml.safe_load_all(handle))
    problems = [p for pod in pods for p in check(pod)]
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
