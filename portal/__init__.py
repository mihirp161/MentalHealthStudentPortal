def create_app(*args, **kwargs):
    """Imported on first use, so the scoring and the keyword matcher can be used without Flask."""
    from .app import create_app as make_app
    return make_app(*args, **kwargs)


__all__ = ["create_app"]
