"""PhotoSort: organise photos into date folders, safely.

The package is split so the logic can be imported and tested without the
command line: scanning, capture-date reading, hashing, planning, applying,
undo, reporting and sample generation each live in their own module.
"""

__all__ = ["__version__"]

__version__ = "1.0.0"
