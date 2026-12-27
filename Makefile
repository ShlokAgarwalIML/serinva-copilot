test:
	python3 -m pytest -q

# Downloads 14 GB, then prepares the posts and trains both versions of the model.
data:
	mkdir -p data/raw data/v1_frozen
	sh scripts/download.sh
	python3 -m pipeline.extract
	python3 -m pipeline.features
	python3 -m pipeline.trends
	python3 -m pipeline.model
	test -f data/v1_frozen/model.pkl || cp data/model.pkl data/v1_frozen/model.pkl
	python3 -m pipeline.pool
	python3 -m v2.extract
	python3 -m v2.features
	python3 -m v2.model
	python3 -m v2.topics words case build
	python3 -m v2.pool market

# Tests on creators used while building.
results:
	python3 scripts/repeat_test.py open
	python3 -m v2.agents open
	python3 -m v2.by_price
	python3 -m v2.staged open
	python3 -m v2.universal 2019

# Repeats the one run on the locked creators.
locked:
	V2_SET=locked python3 -m v2.extract
	V2_SET=locked python3 -m v2.features partition build
	python3 scripts/repeat_test.py locked
	python3 -m v2.agents locked
	python3 -m v2.staged locked

# Tests that were run on version 1 only.
v1:
	for t in "evaluate test" floors india attack chats "blind score"; do python3 -m pipeline.$$t || exit 1; done

.PHONY: test data results locked v1
