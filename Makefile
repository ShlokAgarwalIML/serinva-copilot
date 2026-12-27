PART = test
data:
	sh scripts/download.sh
	python3 -m pipeline.extract
	python3 -m pipeline.features
	python3 -m pipeline.trends
	python3 -m pipeline.model
	python3 -m pipeline.pool
results:
	for t in "evaluate $(PART)" "staged $(PART)" "agents $(PART)" floors india attack chats "blind score"; do python3 -m pipeline.$$t || exit 1; done
locked:
	for t in evaluate staged agents; do python3 -m pipeline.$$t locked || exit 1; done
test:
	python3 -m pytest -q
.PHONY: data results locked test
