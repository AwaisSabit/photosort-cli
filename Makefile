.PHONY: install test demo clean

install:
	pip install -e ".[dev]"

test:
	python -m pytest

demo:
	python -m photosort sample /tmp/photosort-demo-src --force
	python -m photosort scan /tmp/photosort-demo-src --dest /tmp/photosort-demo-out
	python -m photosort scan /tmp/photosort-demo-src --dest /tmp/photosort-demo-out --apply

clean:
	rm -rf /tmp/photosort-demo-src /tmp/photosort-demo-out
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
