# Fixed-point Falcon-512

This repository contains the signer, per-key certifier, and reproduction
scripts for the Falcon-512 precision study. The inputs for the archived
checks are in `code/archived-data` and `code/bench`.

## Reproduce the checks

On Linux, install Bash and Python 3 with `venv` support. From the repository
root, run:

```sh
cd code
bash reproduce.sh
```

The script installs its Python dependencies in a local virtual environment.
It checks the arithmetic and probability bounds and recomputes the cohort
summaries from the archived inputs.

To also compile and test the signer, install GCC, Clang, Make, and the
x86-64 Linux development tools. Run this from `code/`:

```sh
BUILD_SIGNER=1 bash reproduce.sh
```
