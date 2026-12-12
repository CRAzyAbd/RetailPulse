# RetailPulse lab notebook

Work from the repository root with the virtual environment activated. Each numbered
section follows one implementation commit. Run the checks against your local demo only.

## 1. Configuration

Read `src/retailpulse/config.py` and `.env.example`. The environment keeps passwords
out of Git. SQLAlchemy builds a URL from separate fields so special characters in a
password cannot change the host. Install with `python -m pip install -e .` and verify
with `python -m pytest tests/unit/test_config.py`. The next step is to define the inputs.
