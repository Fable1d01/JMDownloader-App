from jm_worker.models import ErrorResponse


class WorkerError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        detail: str = "",
        retryable: bool = False,
        status_code: int = 500,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail
        self.retryable = retryable
        self.status_code = status_code

    def to_response(self) -> ErrorResponse:
        return ErrorResponse(
            code=self.code,
            message=self.message,
            detail=self.detail,
            retryable=self.retryable,
        )
