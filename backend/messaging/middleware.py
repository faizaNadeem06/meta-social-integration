class RawBodyMiddleware:
    """Preserve raw request body for Meta HMAC verification on /webhook."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.rstrip("/") == "/webhook" and request.method == "POST":
            request._body = request.body
            request.META["RAW_BODY"] = request._body
        return self.get_response(request)
