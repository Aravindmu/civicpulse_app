import uuid

from .logging import entry_point_var, request_id_var


class RequestCorrelationMiddleware:
    """Attach a correlation ID (X-Request-ID) to every HTTP request and response."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        tok_req = request_id_var.set(req_id)
        tok_ep = entry_point_var.set("http")
        request.request_id = req_id
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = req_id
            return response
        finally:
            request_id_var.reset(tok_req)
            entry_point_var.reset(tok_ep)
