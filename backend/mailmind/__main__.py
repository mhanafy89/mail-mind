import argparse
import uvicorn

def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--host", default="127.0.0.1")
    cli.add_argument("--port", type=int, default=8765)
    cli.add_argument("--token", required=True)
    args = cli.parse_args()
    import os
    os.environ["MAILMIND_LOCAL_TOKEN"] = args.token
    uvicorn.run("mailmind.api:app", host=args.host, port=args.port, log_level="warning")

if __name__ == "__main__":
    main()
