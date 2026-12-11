.PHONY: env test all site

ENV_NAME := stat159-final

# Create the conda env, or update it when it already exists.
env:
	conda env update -n $(ENV_NAME) -f environment.yml --prune || conda env create -f environment.yml

test:
	pytest

# Wildcard on purpose: adding a notebook does not require editing this file.
all:
	jupyter nbconvert --to notebook --execute --inplace audit/*.ipynb questions/*/analysis.ipynb

# TODO: add a Quarto project (_quarto.yml) before this target can succeed.
site:
	quarto render

# Pattern rule: `make q07` runs that question's notebook and tests.
q%:
	jupyter nbconvert --to notebook --execute --inplace questions/$@_*/analysis.ipynb
	pytest questions/$@_*/
