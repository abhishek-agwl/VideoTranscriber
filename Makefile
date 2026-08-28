.PHONY: dev test build dmg
dev:
	python3.12 -m app.server
test:
	python3.12 -m unittest discover -s tests -v
build:
	./scripts/build.sh
dmg: build
	./packaging/build-dmg.sh
