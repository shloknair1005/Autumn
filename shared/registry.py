"""Strategy registry module.

Supports registering strategies or adapters by (kind, key), creating instances,
and listing registered keys.
"""

from typing import Any, Callable, Dict, List

_REGISTRY: Dict[str, Dict[str, Any]] = {}


def register(kind: str, key: str) -> Callable[[Any], Any]:
    """Decorator to register a class or function under a (kind, key) pair."""
    def decorator(cls_or_fn: Any) -> Any:
        if kind not in _REGISTRY:
            _REGISTRY[kind] = {}
        _REGISTRY[kind][key] = cls_or_fn
        return cls_or_fn
    return decorator


def get(kind: str, key: str) -> Any:
    """Retrieve the registered object for (kind, key), raising KeyError if not found."""
    if kind not in _REGISTRY or key not in _REGISTRY[kind]:
        available = list_registered(kind)
        raise KeyError(f"Unknown registry key '{key}' for kind '{kind}'. Available: {available}")
    return _REGISTRY[kind][key]


def create(kind: str, key: str, **kw: Any) -> Any:
    """Instantiate or call the registered object for (kind, key) with keyword arguments."""
    target = get(kind, key)
    if isinstance(target, type):
        return target(**kw)
    if callable(target):
        return target(**kw)
    return target


def list(kind: str) -> List[str]:
    """List all registered keys for a given kind."""
    return list_registered(kind)


def list_registered(kind: str) -> List[str]:
    """List all registered keys for a given kind."""
    return [k for k in _REGISTRY.get(kind, {}).keys()]


def clear() -> None:
    """Clear all registry entries (used primarily in tests)."""
    _REGISTRY.clear()
