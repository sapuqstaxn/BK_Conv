"""Book Pipeline modular package skeleton.

Architecture patch 1 intentionally moves no behavior. The package exists so
future section extractions can be installed and imported through the manager
contract before feature code is moved.
"""

from .version import ARCHITECTURE_SKELETON_VERSION

__all__ = ["ARCHITECTURE_SKELETON_VERSION"]
