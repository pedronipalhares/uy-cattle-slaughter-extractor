"""Workflow services (extractor output helpers live in extractors.utils)."""


def __getattr__(name):
    # Preserve historical `from utils import save_dataset` callers without
    # shadowing this package with extractors/utils.py or an eager import cycle.
    if name in {"get_api_key", "get_datasets_dir", "get_assets_dir", "ensure_datasets_dir", "touch_file", "save_dataset"}:
        from extractors import utils as helpers
        return getattr(helpers, name)
    raise AttributeError(name)
