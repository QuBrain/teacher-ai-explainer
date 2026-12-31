# Dual-mode entrypoint: standalone today, MCP planned; see projects/backend/README.md.

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description="Teacher AI Explainer")
    parser.add_argument(
        "--mode",
        choices=["standalone", "mcp"],
        default="standalone",
        help="Run mode (default: standalone)",
    )
    args = parser.parse_args()

    if args.mode == "standalone":
        import uvicorn

        from teacher_ai.standalone import app
        from teacher_ai_core.config import resolve_bind

        host, port = resolve_bind()
        uvicorn.run(app, host=host, port=port)
    elif args.mode == "mcp":
        print("MCP mode is not yet implemented. Use --mode standalone.")
        sys.exit(1)


if __name__ == "__main__":
    main()
