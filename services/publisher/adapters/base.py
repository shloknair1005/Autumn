"""Base interface for all social platform publishing adapters."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class PlatformAdapter(ABC):
    """Abstract base strategy for a social platform publisher."""

    @abstractmethod
    def publish(self, text: str, media_paths: Optional[List[str]] = None) -> Dict[str, Any]:
        """Publish content and return a standardized result dictionary:
        {
            "ok": bool,
            "post_url": str | None,
            "error": str | None
        }
        Must not raise for normal platform/business rejections.
        """
        pass
