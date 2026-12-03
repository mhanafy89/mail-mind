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
    # Pass the imported ASGI object to Uvicorn instead of a module-name string.
    # In a PyInstaller one-file build, Uvicorn's dynamic import by string can
    # fail even when the API module was bundled. Importing directly makes this
    # a normal dependency and logs the underlying import traceback if needed.
    from mailmind.api import app

    uvicorn.run(app, host=args.host, port=args.port, log_level="info", access_log=True)

if __name__ == "__main__":
    main()
