from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.middleware.base import BaseHTTPMiddleware
from starlette.middleware.base import BaseHTTPMiddleware as StarletteBaseHTTPMiddleware
import traceback
import time
from datetime import datetime
import uuid

from app.core.exceptions import (
    BaseExamPlatformException, map_to_http_exception,
    DatabaseException, ValidationException, AuthenticationException,
    BusinessLogicException, RateLimitException
)
from app.core.logging import app_logger, log_security_event

class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Global error handling middleware"""
    
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        start_time = time.time()
        
        try:
            response = await call_next(request)
            return response
            
        except BaseExamPlatformException as exc:
            # Handle domain-specific exceptions
            duration = time.time() - start_time
            
            app_logger.error(
                f"Domain exception: {exc.message}",
                extra={
                    "request_id": request_id,
                    "exception_type": type(exc).__name__,
                    "details": exc.details,
                    "duration_ms": round(duration * 1000, 2),
                    "path": str(request.url),
                    "method": request.method
                }
            )
            
            # Map to HTTP exception and return appropriate response
            http_exc = map_to_http_exception(exc)
            return JSONResponse(
                status_code=http_exc.status_code,
                content={
                    "error": {
                        "type": type(exc).__name__,
                        "message": exc.message,
                        "details": exc.details,
                        "request_id": request_id,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                }
            )
            
        except Exception as exc:
            # Handle unexpected exceptions
            duration = time.time() - start_time
            
            app_logger.error(
                f"Unhandled exception: {str(exc)}",
                extra={
                    "request_id": request_id,
                    "exception_type": type(exc).__name__,
                    "duration_ms": round(duration * 1000, 2),
                    "path": str(request.url),
                    "method": request.method,
                    "traceback": traceback.format_exc()
                },
                exc_info=True
            )
            
            # Return generic error response
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": {
                        "type": "InternalServerError",
                        "message": "An unexpected error occurred",
                        "request_id": request_id,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                }
            )

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Request/response logging middleware"""
    
    def __init__(self, app, log_body: bool = False):
        super().__init__(app)
        self.log_body = log_body
    
    async def dispatch(self, request: Request, call_next):
        # Generate request ID if not exists
        request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
        request.state.request_id = request_id
        
        start_time = time.time()
        
        # Extract request info
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")
        
        # Log request
        app_logger.info(
            f"Request started",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": str(request.url),
                "client_ip": client_ip,
                "user_agent": user_agent,
                "content_type": request.headers.get("content-type"),
                "content_length": request.headers.get("content-length")
            }
        )
        
        # Process request
        response = await call_next(request)
        
        # Calculate duration
        duration = time.time() - start_time
        
        # Log response
        app_logger.info(
            f"Request completed",
            extra={
                "request_id": request_id,
                "status_code": response.status_code,
                "duration_ms": round(duration * 1000, 2),
                "response_size": response.headers.get("content-length")
            }
        )
        
        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        
        return response
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request"""
        # Check for forwarded headers first
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct client IP
        return request.client.host if request.client else "unknown"

class SecurityMiddleware(BaseHTTPMiddleware):
    """Security-focused middleware"""
    
    def __init__(self, app):
        super().__init__(app)
        self.suspicious_patterns = [
            "union select", "drop table", "insert into",
            "<script", "javascript:", "onmouseover=",
            "../", "..\\", "/etc/passwd"
        ]
    
    async def dispatch(self, request: Request, call_next):
        request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
        
        # Security checks
        if await self._check_suspicious_request(request, request_id):
            log_security_event(
                "Suspicious request blocked",
                request_id=request_id,
                path=str(request.url),
                method=request.method,
                client_ip=self._get_client_ip(request)
            )
            
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": {
                        "type": "SecurityViolation",
                        "message": "Request blocked due to security policy",
                        "request_id": request_id
                    }
                }
            )
        
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        return response
    
    async def _check_suspicious_request(self, request: Request, request_id: str) -> bool:
        """Check for suspicious request patterns"""
        # Check URL path
        path_lower = str(request.url).lower()
        for pattern in self.suspicious_patterns:
            if pattern in path_lower:
                return True
        
        # Check query parameters
        for key, value in request.query_params.items():
            value_lower = str(value).lower()
            for pattern in self.suspicious_patterns:
                if pattern in value_lower:
                    return True
        
        # Check headers for suspicious values
        for header_value in request.headers.values():
            value_lower = header_value.lower()
            for pattern in self.suspicious_patterns:
                if pattern in value_lower:
                    return True
        
        return False
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request"""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

class PerformanceMonitoringMiddleware(BaseHTTPMiddleware):
    """Performance monitoring middleware"""
    
    def __init__(self, app, slow_request_threshold: float = 1.0):
        super().__init__(app)
        self.slow_request_threshold = slow_request_threshold
    
    async def dispatch(self, request: Request, call_next):
        request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
        start_time = time.time()
        
        response = await call_next(request)
        
        duration = time.time() - start_time
        
        # Log slow requests
        if duration > self.slow_request_threshold:
            app_logger.warning(
                f"Slow request detected",
                extra={
                    "request_id": request_id,
                    "duration_ms": round(duration * 1000, 2),
                    "threshold_ms": self.slow_request_threshold * 1000,
                    "method": request.method,
                    "path": str(request.url),
                    "status_code": response.status_code
                }
            )
        
        # Add performance headers
        response.headers["X-Response-Time"] = f"{round(duration * 1000, 2)}ms"
        
        return response

class CacheControlMiddleware(BaseHTTPMiddleware):
    """Cache control middleware for different endpoints"""
    
    def __init__(self, app):
        super().__init__(app)
        self.cache_rules = {
            "/api/v1/leaderboard": "public, max-age=300",  # 5 minutes
            "/api/v1/results": "private, max-age=600",     # 10 minutes
            "/api/v1/user-result": "private, max-age=3600", # 1 hour
            "/api/v1/prediction-history": "private, max-age=1800"  # 30 minutes
        }
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Apply cache headers based on path
        path = request.url.path
        
        for route_pattern, cache_header in self.cache_rules.items():
            if path.startswith(route_pattern):
                response.headers["Cache-Control"] = cache_header
                break
        else:
            # Default: no cache for API endpoints
            if path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
        
        return response

# Custom exception handlers
async def validation_exception_handler(request: Request, exc: ValidationException):
    """Handle validation exceptions"""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "type": "ValidationError",
                "message": exc.message,
                "details": exc.details,
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        }
    )

async def authentication_exception_handler(request: Request, exc: AuthenticationException):
    """Handle authentication exceptions"""
    log_security_event(
        "Authentication failure",
        request_id=getattr(request.state, 'request_id', 'unknown'),
        path=str(request.url),
        message=exc.message
    )
    
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={
            "error": {
                "type": "AuthenticationError",
                "message": exc.message,
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        },
        headers={"WWW-Authenticate": "Bearer"}
    )

async def rate_limit_exception_handler(request: Request, exc: RateLimitException):
    """Handle rate limit exceptions"""
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={
            "error": {
                "type": "RateLimitExceeded",
                "message": exc.message,
                "details": exc.details,
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        },
        headers={"Retry-After": "60"}
    )

async def database_exception_handler(request: Request, exc: DatabaseException):
    """Handle database exceptions"""
    app_logger.error(
        f"Database error: {exc.message}",
        extra={
            "request_id": getattr(request.state, 'request_id', 'unknown'),
            "details": exc.details
        }
    )
    
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "error": {
                "type": "ServiceUnavailable",
                "message": "Database temporarily unavailable",
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        }
    )

# Health check middleware
class HealthCheckMiddleware(BaseHTTPMiddleware):
    """Health check middleware"""
    
    async def dispatch(self, request: Request, call_next):
        # Handle health check requests immediately
        if request.url.path == "/health":
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={
                    "status": "healthy",
                    "timestamp": datetime.utcnow().isoformat(),
                    "version": "1.0.0"
                }
            )
        
        return await call_next(request)