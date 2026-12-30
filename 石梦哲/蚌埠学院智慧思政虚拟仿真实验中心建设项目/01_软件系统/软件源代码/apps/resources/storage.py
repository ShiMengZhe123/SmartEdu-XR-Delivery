from pathlib import Path

from django.core.files.storage import Storage, default_storage
from django.utils.deconstruct import deconstructible


@deconstructible
class LearningResourceStorage(Storage):
    """Storage boundary for future cloud/offline/XRS asset backends."""

    def _save(self, name, content):
        safe_name = Path(name).name
        return default_storage.save(name.replace(Path(name).name, safe_name), content)

    def _open(self, name, mode="rb"):
        return default_storage.open(name, mode)

    def delete(self, name):
        if name and default_storage.exists(name):
            return default_storage.delete(name)
        return None

    def exists(self, name):
        return bool(name) and default_storage.exists(name)

    def size(self, name):
        return default_storage.size(name)

    def url(self, name):
        raise NotImplementedError("Learning resources are served only through protected views.")
