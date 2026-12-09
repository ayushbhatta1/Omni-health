class ModelUnavailableError(RuntimeError):
    """A modality's ML packages or weights are not installed on this machine."""

    def __init__(self, modality: str):
        super().__init__(modality)
        self.modality = modality


class InputDecodeError(ValueError):
    """An uploaded file could not be decoded as the modality it claims to be."""

    def __init__(self, modality: str):
        super().__init__(modality)
        self.modality = modality
