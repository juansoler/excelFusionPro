"""Logging setup utilities."""
import logging


def setup_app_logging(level=logging.INFO):
    """Set up basic console logging for the application."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
