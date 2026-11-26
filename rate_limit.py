from slowapi.util import get_remote_address
from fastapi import Request
from slowapi import Limiter

def get_rate_limit_key(request: Request) -> str:
    user_id = getattr(request.state, "user_id", None)
    if user_id is not None:
        return f"user:{user_id}"
    return f"ip:{get_remote_address(request)}"

limiter = Limiter(key_func=get_rate_limit_key)