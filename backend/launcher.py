import argparse
import uvicorn

from backend.main import app


def main() -> None:
    parser = argparse.ArgumentParser(description="Novel AI Generator backend launcher")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=32123)
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port, reload=False, workers=1)


if __name__ == "__main__":
    main()
