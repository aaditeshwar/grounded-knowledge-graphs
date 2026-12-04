SEFT ?= ../seft
PY ?= python3

.PHONY: all kg derived serve
all: kg derived

kg:
	$(PY) code/seft_to_grounded_kg/transform_seft.py --seft $(SEFT)

derived: kg
	$(PY) code/seft_rules_to_derived/derive_rules.py --seft $(SEFT)

serve:
	$(PY) -m http.server 8000
