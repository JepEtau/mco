
class Slot:
    def __init__(self, name: str) -> None:
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_val", None)

    def _set(self, val) -> None:
        object.__setattr__(self, "_val", val)

    def _get(self):
        val = object.__getattribute__(self, "_val")
        if val is None:
            raise RuntimeError(f"{object.__getattribute__(self, '_name')} not initialized")
        return val

    def __getitem__(self, key):
        return self._get()[key]

    def __getattr__(self, name):
        return getattr(self._get(), name)

    def __bool__(self) -> bool:
        return object.__getattribute__(self, "_val") is not None

    def __repr__(self) -> str:
        return repr(object.__getattribute__(self, "_val"))

    def __str__(self) -> str:
        return str(self._get())
