# devops-helm-test-hooks

A small Helm chart that serves a static page with nginx and ships `helm test`
hooks to check the release after an install or upgrade.

## What it demonstrates

- A `helm.sh/hook: test` pod that calls the Service by name and fails the
  release test if the page does not answer.
- A second test pod that checks the rendered config reached the container.
- Hook pods that are hardened like the workload: non-root, read-only root
  filesystem, dropped capabilities, resource limits and a hard deadline.
- A checker that renders the chart and verifies every test pod's annotations
  and hardening, so a hook that would linger or run as root fails in CI.

## Usage

```sh
helm install web charts/web-tests -f charts/web-tests/values-dev.yaml
helm test web --logs
```

Test pods are deleted on success (`hook-succeeded`) and replaced on the next
run (`before-hook-creation`); failed pods stay so their logs can be read.

## Validate

```sh
make validate
```

Needs `helm`, `kubeconform` and Python 3 with PyYAML.

## Design notes

- Both test pods share one pod-spec helper, so the deadline, `restartPolicy`
  and security context cannot drift between hooks.
- `activeDeadlineSeconds` bounds each test; without it a pod stuck pulling an
  image would keep `helm test` waiting until the client timeout.
- Test pods mount no service account token; they only need the Service DNS name.
- The checker reads the rendered manifests rather than the templates, so it
  sees what `helm test` would actually create for each values file.

Verified with Helm v4.3.0, kubeconform v0.6.7 (`-strict`, Kubernetes 1.33.0)
and Python 3.12. `helm test` itself needs a cluster and was not run here.
