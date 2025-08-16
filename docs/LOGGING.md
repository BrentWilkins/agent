# Logging Configuration

This document describes the centralized logging system implemented for the agent package.

## Overview

The agent package uses a centralized logging configuration that provides:

- **Console output** with Rich formatting for interactive use
- **File logging** with automatic rotation to prevent huge log files
- **Cross-platform log directory** following OS conventions
- **Environment variable configuration** for easy customization
- **Appropriate log levels** for different types of information

## Log Locations

### Default Log Directory

The logging system automatically creates log directories in platform-appropriate locations:

- **Linux/macOS**: `~/.local/share/agent/logs/`
- **Windows**: `%APPDATA%/agent/logs/`

### Log Files

- **Main log file**: `agent.log` - Contains all application logs
- **Log rotation**: Files are rotated when they reach 10MB, keeping 5 backup files
- **Format**: `YYYY-MM-DD HH:MM:SS - module_name - LEVEL - message`

## Configuration

### Environment Variables

You can customize logging behavior using these environment variables:

```bash
# Console log level (DEBUG, INFO, WARNING, ERROR)
export AGENT_LOG_LEVEL=INFO

# File log level (DEBUG, INFO, WARNING, ERROR)  
export AGENT_FILE_LOG_LEVEL=DEBUG

# Enable/disable file logging (true/false)
export AGENT_LOG_TO_FILE=true

# Enable verbose logging (sets console to DEBUG)
export AGENT_VERBOSE=true
```

### CLI Options

The CLI provides options to control logging:

```bash
# Verbose mode (DEBUG level console output)
agent --verbose config show

# Quiet mode (WARNING and ERROR only)
agent --quiet config show
```

## Log Levels

The system uses standard Python logging levels:

- **DEBUG**: Detailed information for debugging (request details, success messages)
- **INFO**: General operational information (throttling, initialization)
- **WARNING**: Important events that might need attention (429 retries, auto-save failures)
- **ERROR**: Error conditions that need immediate attention (connection failures, exceptions)

## Module-Specific Logging

### rate_limited_request.py
- **INFO**: Throttling delays
- **DEBUG**: Request sending and success messages
- **WARNING**: 429 retry attempts

### agent_core.py
- **INFO**: Initialization, code generation success, model updates
- **DEBUG**: Request details, code extraction
- **ERROR**: API failures, parsing errors

### conversation.py
- **INFO**: Initialization, conversation management
- **DEBUG**: Message additions, context loading
- **WARNING**: Auto-save failures

### docker_runner.py
- **INFO**: Docker connection, image pulling, cleanup
- **DEBUG**: Container lifecycle, file operations
- **ERROR**: Docker connection failures, execution errors

## Usage in Code

### Getting a Logger

```python
from logging_config import get_logger

logger = get_logger(__name__)
```

### Logging Messages

```python
logger.debug("Detailed debugging information")
logger.info("General operational information")
logger.warning("Something unexpected happened")
logger.error("An error occurred")
```

### Initializing Logging

```python
from logging_config import init_logging

# Basic setup
init_logging()

# Verbose mode
init_logging(verbose=True)

# Quiet mode
init_logging(quiet=True)
```

## Third-Party Library Logging

The system automatically reduces noise from third-party libraries:

- `urllib3`: Set to WARNING level
- `requests`: Set to WARNING level  
- `docker`: Set to WARNING level

## File Permissions

If the system cannot create the log directory or write log files (due to permissions), it will:

1. Display a warning message
2. Continue with console-only logging
3. Not crash the application

## Log File Rotation

Log files are automatically rotated to prevent them from growing too large:

- **Max size**: 10MB per file
- **Backup count**: 5 files kept
- **Naming**: `agent.log`, `agent.log.1`, `agent.log.2`, etc.

## Troubleshooting

### No Log File Created

1. Check permissions on the log directory
2. Verify `AGENT_LOG_TO_FILE` is not set to `false`
3. Check available disk space

### Too Much Console Output

1. Use `--quiet` flag with CLI commands
2. Set `AGENT_LOG_LEVEL=WARNING` environment variable

### Missing Debug Information

1. Use `--verbose` flag with CLI commands
2. Set `AGENT_VERBOSE=true` environment variable
3. Check the log file for detailed DEBUG messages

## Examples

### Basic Usage

```bash
# Normal operation
agent config show

# Verbose debugging
agent --verbose llm generate "write a hello world function"

# Quiet operation
agent --quiet docker run script.py
```

### Environment Configuration

```bash
# Enable debug logging to console
export AGENT_VERBOSE=true
agent config show

# Disable file logging
export AGENT_LOG_TO_FILE=false
agent config show

# Custom log levels
export AGENT_LOG_LEVEL=WARNING
export AGENT_FILE_LOG_LEVEL=INFO
agent config show
```