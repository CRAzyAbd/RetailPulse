import argparse
import logging
from pathlib import Path

from sqlalchemy import create_engine

from .config import database_url
from .pipeline import run


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and load a retail CSV batch")
    parser.add_argument("--source", type=Path, default=Path("data/sample"))
    parser.add_argument("--validate-only", action="store_true", help="skip PostgreSQL")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    engine = None
    try:
        if not args.validate_only:
            engine = create_engine(database_url(), hide_parameters=True,
                                   connect_args={"connect_timeout": 5})
        run(args.source, Path("data"), engine)
    except (OSError, ValueError, RuntimeError) as exc:
        logging.error("%s", exc)
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
