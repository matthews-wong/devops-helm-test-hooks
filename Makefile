CHART := charts/web-tests
K8S_VERSION := 1.33.0
ENVS := dev prod

.PHONY: validate lint render test

validate: lint render test

lint:
	helm lint $(CHART) $(foreach e,$(ENVS),-f $(CHART)/values-$(e).yaml)

render:
	@for env in $(ENVS); do \
		helm template wt $(CHART) -f $(CHART)/values-$$env.yaml > /tmp/wt-$$env.yaml || exit 1; \
		kubeconform -strict -summary -kubernetes-version $(K8S_VERSION) /tmp/wt-$$env.yaml || exit 1; \
		python3 scripts/check_test_hooks.py /tmp/wt-$$env.yaml || exit 1; \
	done

test:
	python3 -m unittest discover -s tests -t .
