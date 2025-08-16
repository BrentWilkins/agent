"""Centralized logging configuration for the agent package.

This module provides a unified logging setup that can be used across all modules
in the agent package. It supports both console output (with Rich formatting)
and file logging with appropriate log rotation.

For pip-installed packages, the standard approach is:
1. Log to user's home directory under ~/.local/share/app_name/logs/ (Linux/Mac)
2. Log to %APPDATA%/app_name/logs/ (Windows)
3. Provide console output for interactive use
4. Allow users to configure log levels via environment variables
"""

import logging
import logging.handlers
import os
from pathlib import Path
import sys
from typing import Any

from rich.console import Console
from rich.logging import RichHandler


def get_log_directory() -> Path:
    """Get the appropriate log directory for the current platform.

    Returns:
        Path: The log directory path, creating it if it doesn't exist.
    """
    if sys.platform == 'win32':
        # Windows: Use APPDATA
        base_dir = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
    else:
        # Linux/Mac: Use XDG Base Directory specification
        base_dir = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share'))

    log_dir = base_dir / 'agent' / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def setup_logging(console_level: str = 'INFO', file_level: str = 'DEBUG', log_to_file: bool = True, console: Console | None = None) -> None:
    """Set up centralized logging configuration.

    Args:
        console_level: Log level for console output (DEBUG, INFO, WARNING, ERROR)
        file_level: Log level for file output (DEBUG, INFO, WARNING, ERROR)
        log_to_file: Whether to enable file logging
        console: Rich console instance to use (creates new one if None)
    """
    # Convert string levels to logging constants
    console_level_int = getattr(logging, console_level.upper())
    file_level_int = getattr(logging, file_level.upper())

    # Create console if not provided
    if console is None:
        console = Console()

    # Clear any existing handlers
    root_logger = logging.getLogger()
    root_logger.handlers.clear()

    # Set root logger to capture everything
    root_logger.setLevel(logging.DEBUG)

    handlers: list[logging.Handler] = []

    # Console handler with Rich formatting
    console_handler = RichHandler(console=console, rich_tracebacks=True, show_time=True, show_path=True)
    console_handler.setLevel(console_level_int)
    console_handler.setFormatter(logging.Formatter(fmt='%(message)s', datefmt='[%X]'))
    handlers.append(console_handler)

    # File handler with rotation (if enabled)
    if log_to_file:
        try:
            log_dir = get_log_directory()
            log_file = log_dir / 'agent.log'

            # Use RotatingFileHandler to prevent huge log files
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=10 * 1024 * 1024,  # 10MB
                backupCount=5,
                encoding='utf-8',
            )
            file_handler.setLevel(file_level_int)
            file_handler.setFormatter(
                logging.Formatter(fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
            )
            handlers.append(file_handler)

        except (OSError, PermissionError) as e:
            # If we can't write to the log directory, just log to console
            console.print(f'[yellow]Warning: Could not set up file logging: {e}[/yellow]')

    # Configure root logger with all handlers
    for handler in handlers:
        root_logger.addHandler(handler)

    # Set specific logger levels for noisy third-party libraries
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('docker').setLevel(logging.WARNING)


def sanitize_for_logging(data: Any, max_length: int = 100, sensitive_keys: set[str] | None = None) -> str:
    """Sanitize data for safe logging by truncating and redacting sensitive information.

    Args:
        data: The data to sanitize (dict, list, str, or other)
        max_length: Maximum length for string representations
        sensitive_keys: Set of keys to redact in dictionaries

    Returns:
        str: Sanitized string representation safe for logging
    """
    if sensitive_keys is None:
        sensitive_keys = {'api_key', 'token', 'password', 'secret', 'key', 'authorization', 'auth', 'credential', 'id', 'user_id'}

    def _sanitize_value(value: Any, key_name: str | None = None) -> Any:
        # Check if this key should be redacted
        if key_name and any(sensitive in key_name.lower() for sensitive in sensitive_keys):
            return f'{value[:4]}***{value[-4:]}' if isinstance(value, str) and len(value) > 8 else '***'

        # Handle different data types
        if isinstance(value, dict):
            return {k: _sanitize_value(v, k) for k, v in value.items()}

        if isinstance(value, list):
            if len(value) > 3:
                return [_sanitize_value(v) for v in value[:3]] + [f'... ({len(value) - 3} more items)']
            return [_sanitize_value(v) for v in value]

        if isinstance(value, str) and len(value) > max_length:
            return f'{value[:max_length]}... (truncated, total: {len(value)} chars)'

        return value

    try:
        sanitized = _sanitize_value(data)
        result = str(sanitized)
        if len(result) > max_length * 2:  # If still too long after sanitization
            return f'{result[: max_length * 2]}... (truncated)'
        return result
    except Exception:
        # Fallback for any serialization issues
        return f'<{type(data).__name__} object - unable to sanitize safely>'


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for the given module name.

    Args:
        name: Usually __name__ from the calling module

    Returns:
        logging.Logger: Configured logger instance
    """
    return logging.getLogger(name)


def configure_from_environment() -> dict[str, Any]:
    """Configure logging based on environment variables.

    Environment variables:
        AGENT_LOG_LEVEL: Console log level (default: INFO)
        AGENT_FILE_LOG_LEVEL: File log level (default: DEBUG)
        AGENT_LOG_TO_FILE: Enable file logging (default: true)
        AGENT_VERBOSE: Enable verbose logging (sets console to DEBUG)

    Returns:
        dict: Configuration dictionary used
    """
    config = {
        'console_level': os.environ.get('AGENT_LOG_LEVEL', 'INFO').upper(),
        'file_level': os.environ.get('AGENT_FILE_LOG_LEVEL', 'DEBUG').upper(),
        'log_to_file': os.environ.get('AGENT_LOG_TO_FILE', 'true').lower() in ('true', '1', 'yes'),
    }

    # Handle verbose flag
    if os.environ.get('AGENT_VERBOSE', '').lower() in ('true', '1', 'yes'):
        config['console_level'] = 'DEBUG'

    return config


# Convenience function for quick setup
def init_logging(verbose: bool = False, quiet: bool = False) -> None:
    """Initialize logging with sensible defaults.

    Args:
        verbose: Enable debug-level console logging
        quiet: Reduce console logging to warnings and errors only
    """
    if verbose:
        console_level = 'DEBUG'
    elif quiet:
        console_level = 'WARNING'
    else:
        console_level = 'INFO'

    setup_logging(console_level=console_level)
