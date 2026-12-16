"""小黑桌面宠物 (Xiaohei Desktop Pet) 核心包。"""

__all__ = ["PetApp"]


def __getattr__(name: str):
    if name == "PetApp":
        from .app import PetApp
        return PetApp
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
