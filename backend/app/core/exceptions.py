from fastapi import HTTPException, status


class APIError(HTTPException):
    def __init__(self, status_code: int, detail: str, error_code: str):
        super().__init__(status_code=status_code, detail={"detail": detail, "error_code": error_code})


def unauthorized(detail: str = "Invalid authentication credentials", error_code: str = "INVALID_TOKEN") -> APIError:
    return APIError(status.HTTP_401_UNAUTHORIZED, detail, error_code)


def not_found(resource: str) -> APIError:
    return APIError(status.HTTP_404_NOT_FOUND, f"{resource} not found", "NOT_FOUND")


def forbidden(detail: str = "Insufficient permissions", error_code: str = "FORBIDDEN") -> APIError:
    return APIError(status.HTTP_403_FORBIDDEN, detail, error_code)


def rate_limited(retry_after: int, detail: str = "Too many failed login attempts. Try again later.") -> APIError:
    exc = APIError(status.HTTP_429_TOO_MANY_REQUESTS, detail, "RATE_LIMITED")
    exc.headers = {"Retry-After": str(retry_after)}
    return exc
