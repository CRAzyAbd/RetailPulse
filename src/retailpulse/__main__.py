import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

from .config import database_url
from .pipeline import run


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and load a retail CSV batch")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--api-url", help="cursor-paginated JSON endpoint")
    source.add_argument("--source", type=Path, default=Path("data/sample"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--delta", action="store_true", help="stream an atomic incremental delivery")
    mode.add_argument("--validate-only", action="store_true", help="skip PostgreSQL")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_dotenv(Path(".env"))
    engine = None
    try:
        if not args.validate_only:
            engine = create_engine(
                database_url(), hide_parameters=True, connect_args={"connect_timeout": 5}
            )
        run(args.api_url or args.source, Path("data"), engine, delta=args.delta)
    except (OSError, ValueError, RuntimeError) as exc:
        logging.error("%s", exc)
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
