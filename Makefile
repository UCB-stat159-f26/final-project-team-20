.PHONY: help env test all site clean

ENV_NAME := stat159-final

help:
	@echo "make env     create or update the $(ENV_NAME) conda environment"
	@echo "make test    run pytest (questions/, importlib mode)"
	@echo "make all     execute the audit notebook and every question notebook"
	@echo "make site    render the Quarto site into docs/"
	@echo "make clean   remove caches (not data, figures, or docs/)"
	@echo "make q01     execute that question's notebook and its tests"
	@echo "make q02 ... make q08    same shortcut for each question"

# Create the conda env, or update it when it already exists.
env:
	conda env update -n $(ENV_NAME) -f environment.yml --prune || conda env create -f environment.yml

test:
	pytest

# Executes notebooks in place. Q7 and Q8 call download_data.py first.
# Those scripts still have TODO_URL, so a fresh clone stops there until the URLs are filled in.
all:
	jupyter nbconvert --to notebook --execute --inplace audit/*.ipynb questions/*/analysis.ipynb

site:
	quarto render

clean:
	rm -rf .pytest_cache .quarto
	find . -type d \( -name __pycache__ -o -name .ipynb_checkpoints \) -prune -exec rm -rf {} +

# q01 through q08. The stem matches questions/q01_*/ and the same for q02-q08.
q%:
	jupyter nbconvert --to notebook --execute --inplace questions/$@_*/analysis.ipynb
	pytest questions/$@_*/
