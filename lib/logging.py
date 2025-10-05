import logging
"""
Common utilities for logging configuration
"""

COLORS = {
    "DEBUG": "\033[90m",          # Gray
    "INFO": "\033[94m",           # Blue
    "WARNING": "\033[38;5;208m",  # Orange
    "ERROR": "\033[91m",          # Red
    "RESET": "\033[0m",
}

class ColorFormatter(logging.Formatter):
    """Custom formatter that adds colors to log levels."""

    def format(self, record):
        color = COLORS.get(record.levelname, COLORS["RESET"])
        message = super().format(record)
        return f"{color}{message}{COLORS['RESET']}"

def setup_logging(verbose=False, quiet=False):
    """Configure logging based on verbosity settings"""
    if quiet:
        level = logging.ERROR
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    
    handler = logging.StreamHandler()
    formatter = ColorFormatter(
        fmt="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)

    # Avoid duplicate handlers
    if not root.handlers:
        root.addHandler(handler)
    else:
        root.handlers.clear()
        root.addHandler(handler)