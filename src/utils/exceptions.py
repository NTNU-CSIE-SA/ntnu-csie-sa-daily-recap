"""Custom exceptions for NCSA-DR Daily Recap."""


class NCSADRError(Exception):
    """Base exception for NCSA-DR Daily Recap."""

    def __init__(self, message: str, error_code: str = None) -> None:
        """Initialize the exception.
        
        Args:
            message: Error message
            error_code: Optional error code
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code


class ConfigurationError(NCSADRError):
    """Configuration-related errors."""

    def __init__(self, message: str, missing_vars: list = None) -> None:
        """Initialize the configuration error.
        
        Args:
            message: Error message
            missing_vars: List of missing configuration variables
        """
        super().__init__(message, "CONFIG_ERROR")
        self.missing_vars = missing_vars or []


class DiscordError(NCSADRError):
    """Discord API-related errors."""

    def __init__(self, message: str, status_code: int = None) -> None:
        """Initialize the Discord error.
        
        Args:
            message: Error message
            status_code: Optional HTTP status code
        """
        super().__init__(message, "DISCORD_ERROR")
        self.status_code = status_code


class GeminiError(NCSADRError):
    """Gemini API-related errors."""

    def __init__(self, message: str, model: str = None) -> None:
        """Initialize the Gemini error.
        
        Args:
            message: Error message
            model: Optional model name
        """
        super().__init__(message, "GEMINI_ERROR")
        self.model = model


class ProcessingError(NCSADRError):
    """Message processing-related errors."""

    def __init__(self, message: str, step: str = None) -> None:
        """Initialize the processing error.
        
        Args:
            message: Error message
            step: Optional processing step
        """
        super().__init__(message, "PROCESSING_ERROR")
        self.step = step


class StorageError(NCSADRError):
    """Storage-related errors."""

    def __init__(self, message: str, file_path: str = None) -> None:
        """Initialize the storage error.
        
        Args:
            message: Error message
            file_path: Optional file path
        """
        super().__init__(message, "STORAGE_ERROR")
        self.file_path = file_path


class ValidationError(NCSADRError):
    """Data validation errors."""

    def __init__(self, message: str, field: str = None) -> None:
        """Initialize the validation error.
        
        Args:
            message: Error message
            field: Optional field name
        """
        super().__init__(message, "VALIDATION_ERROR")
        self.field = field
