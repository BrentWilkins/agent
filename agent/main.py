#!/usr/bin/env python3
"""Main entry point for the AI Agent CLI.

This provides backwards compatibility and a simple entry point.
"""

import sys

from .cli import app

# ruff: NoQA: T201  Allow print in this code


def main() -> None:
    """Main entry point - runs the CLI application."""
    try:
        app()
    except KeyboardInterrupt:
        print('\nGoodbye!')
        sys.exit(0)
    except ImportError as e:
        print(f'Import error: {e}')
        print('Make sure all dependencies are installed: pip install -e .')
        sys.exit(1)
    except Exception as e:
        print(f'Error: {e}')
        sys.exit(1)


if __name__ == '__main__':
    main()
