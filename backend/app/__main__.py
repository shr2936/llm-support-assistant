import argparse

import uvicorn

from .main import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the LLM support assistant API (and built UI, if present).")
    parser.add_argument("--port", type=int, default=8110)
    args = parser.parse_args()
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
