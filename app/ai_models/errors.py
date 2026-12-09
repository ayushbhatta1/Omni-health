class ModelUnavailableError(RuntimeError):
    """A modality's ML packages or weights are not installed on this machine."""

    def __init__(self, modality: str):
        super().__init__(modality)
        self.modality = modality
