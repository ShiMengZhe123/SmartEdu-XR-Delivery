from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied as DRFPermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.views import exception_handler

from .responses import error_response


ERROR_CODES = {
    NotAuthenticated: ("authentication_required", 401),
    AuthenticationFailed: ("authentication_failed", 401),
    DRFPermissionDenied: ("permission_denied", 403),
    NotFound: ("not_found", 404),
    Http404: ("not_found", 404),
    PermissionDenied: ("permission_denied", 403),
    ValidationError: ("validation_error", 400),
    DjangoValidationError: ("validation_error", 400),
    Throttled: ("rate_limited", 429),
}


def api_exception_handler(exc, context):
    if isinstance(exc, APIError):
        return error_response(
            code=exc.code,
            message=str(exc.detail),
            details=exc.details,
            status=exc.status_code,
        )
    response = exception_handler(exc, context)
    if response is None:
        if isinstance(exc, DjangoValidationError):
            return error_response(
                code="validation_error",
                message="提交数据不符合要求。",
                details=exc.message_dict if hasattr(exc, "message_dict") else exc.messages,
                status=400,
            )
        return None
    code, status = next(
        (
            mapping
            for exception_type, mapping in ERROR_CODES.items()
            if isinstance(exc, exception_type)
        ),
        ("api_error", response.status_code),
    )
    if isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
        details = None
    else:
        message = "请求未通过校验。"
        details = response.data
    return error_response(
        code=code,
        message=message,
        status=status,
        details=details,
    )


class APIError(APIException):
    status_code = 400
    default_detail = "请求失败。"

    def __init__(self, message, *, code="api_error", status_code=400, details=None):
        self.status_code = status_code
        self.code = code
        self.details = details
        super().__init__(message)
