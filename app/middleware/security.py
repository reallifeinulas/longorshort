"""
Security Middleware
Request authentication, rate limiting, and security headers
"""

import time
import hashlib
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from fastapi import Request, Response, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
import logging

logger = logging.getLogger("longorshort.security")

class SecurityMiddleware(BaseHTTPMiddleware):
    """
    Security middleware for rate limiting and security headers
    """
    
    def __init__(self, app):
        super().__init__(app)
        
        # Rate limiting storage
        self.rate_limit_storage: Dict[str, List[float]] = defaultdict(list)
        
        # Security configuration
        self.rate_limit_requests = 100  # requests per minute
        self.rate_limit_window = 60    # seconds
        
        # Paths that don't require rate limiting
        self.rate_limit_exempt_paths = [
            "/health",
            "/docs",
            "/redoc",
            "/openapi.json"
        ]
    
    async def dispatch(self, request: Request, call_next):
        """Process request through security middleware"""
        
        # Get client IP
        client_ip = self._get_client_ip(request)
        
        # Apply rate limiting
        if not self._is_rate_limit_exempt(request.url.path):
            if not self._check_rate_limit(client_ip):
                logger.warning(f"🚫 Rate limit exceeded for IP: {client_ip}")
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please try again later.",
                    headers={"Retry-After": "60"}
                )
        
        # Record request
        self._record_request(client_ip)
        
        # Process request
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # Add security headers
        response = self._add_security_headers(response)
        
        # Add performance headers
        response.headers["X-Process-Time"] = str(round(process_time * 1000, 2))
        
        # Log request
        self._log_request(request, response, client_ip, process_time)
        
        return response
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request"""
        # Check for forwarded headers (behind proxy)
        forwarded_ip = request.headers.get("X-Forwarded-For")
        if forwarded_ip:
            return forwarded_ip.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct connection IP
        return request.client.host if request.client else "unknown"
    
    def _is_rate_limit_exempt(self, path: str) -> bool:
        """Check if path is exempt from rate limiting"""
        return any(exempt_path in path for exempt_path in self.rate_limit_exempt_paths)
    
    def _check_rate_limit(self, client_ip: str) -> bool:
        """Check if client IP is within rate limits"""
        current_time = time.time()
        
        # Get request history for this IP
        request_times = self.rate_limit_storage[client_ip]
        
        # Remove old requests outside the window
        cutoff_time = current_time - self.rate_limit_window
        request_times = [t for t in request_times if t > cutoff_time]
        
        # Update storage
        self.rate_limit_storage[client_ip] = request_times
        
        # Check if within limits
        return len(request_times) < self.rate_limit_requests
    
    def _record_request(self, client_ip: str):
        """Record request timestamp for rate limiting"""
        current_time = time.time()
        self.rate_limit_storage[client_ip].append(current_time)
    
    def _add_security_headers(self, response: Response) -> Response:
        """Add security headers to response"""
        
        # CORS headers (already handled by CORS middleware, but can be customized)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # Custom headers
        response.headers["X-API-Version"] = "1.0.0"
        response.headers["X-Service"] = "LongOrShort Trading API"
        
        # Remove server header for security
        if "server" in response.headers:
            del response.headers["server"]
        
        return response
    
    def _log_request(self, request: Request, response: Response, 
                    client_ip: str, process_time: float):
        """Log request details"""
        
        # Basic request info
        method = request.method
        path = request.url.path
        status_code = response.status_code
        
        # User agent
        user_agent = request.headers.get("User-Agent", "unknown")
        
        # Log level based on status code
        if status_code >= 500:
            log_level = logging.ERROR
        elif status_code >= 400:
            log_level = logging.WARNING
        else:
            log_level = logging.INFO
        
        # Log message
        logger.log(
            log_level,
            f"{method} {path} {status_code} {process_time*1000:.2f}ms IP={client_ip} UA='{user_agent[:50]}'"
        )
    
    def get_rate_limit_stats(self) -> Dict:
        """Get rate limiting statistics"""
        current_time = time.time()
        cutoff_time = current_time - self.rate_limit_window
        
        stats = {
            "active_ips": 0,
            "total_requests_last_minute": 0,
            "top_ips": [],
            "timestamp": datetime.utcnow().isoformat()
        }
        
        ip_request_counts = {}
        
        for ip, request_times in self.rate_limit_storage.items():
            # Count recent requests
            recent_requests = [t for t in request_times if t > cutoff_time]
            
            if recent_requests:
                stats["active_ips"] += 1
                stats["total_requests_last_minute"] += len(recent_requests)
                ip_request_counts[ip] = len(recent_requests)
        
        # Top IPs by request count
        sorted_ips = sorted(ip_request_counts.items(), key=lambda x: x[1], reverse=True)
        stats["top_ips"] = sorted_ips[:10]  # Top 10 IPs
        
        return stats

class APIKeyAuth:
    """
    API Key authentication handler
    """
    
    def __init__(self):
        # In production, these would be stored in database
        self.api_keys = {
            "test_key_123": {
                "name": "Test API Key",
                "permissions": ["read", "write"],
                "rate_limit": 1000,  # higher limit for API keys
                "created_at": datetime.utcnow()
            }
        }
    
    def authenticate(self, api_key: str) -> Optional[Dict]:
        """Authenticate API key"""
        if api_key in self.api_keys:
            key_info = self.api_keys[api_key]
            logger.info(f"🔑 API key authenticated: {key_info['name']}")
            return key_info
        
        logger.warning(f"🚫 Invalid API key attempted: {api_key[:10]}...")
        return None
    
    def check_permission(self, key_info: Dict, required_permission: str) -> bool:
        """Check if API key has required permission"""
        return required_permission in key_info.get("permissions", [])

class JWTAuth:
    """
    JWT token authentication handler
    """
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key
        self.bearer_scheme = HTTPBearer()
    
    async def authenticate(self, credentials: HTTPAuthorizationCredentials) -> Dict:
        """Authenticate JWT token"""
        try:
            # In production, use proper JWT library like python-jose
            token = credentials.credentials
            
            # Placeholder validation
            if token.startswith("valid_jwt_"):
                return {
                    "user_id": "test_user",
                    "username": "testuser",
                    "permissions": ["read", "write"]
                }
            
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"}
            )
            
        except Exception as e:
            logger.error(f"❌ JWT authentication error: {e}")
            raise HTTPException(
                status_code=401,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"}
            )

# Security utilities
def hash_sensitive_data(data: str) -> str:
    """Hash sensitive data for logging"""
    return hashlib.sha256(data.encode()).hexdigest()[:16]

def sanitize_input(input_str: str, max_length: int = 100) -> str:
    """Sanitize user input"""
    if not isinstance(input_str, str):
        return ""
    
    # Remove potential XSS characters
    dangerous_chars = ['<', '>', '"', "'", '&', '\n', '\r', '\t']
    sanitized = input_str
    
    for char in dangerous_chars:
        sanitized = sanitized.replace(char, '')
    
    # Truncate to max length
    return sanitized[:max_length]

def is_valid_symbol(symbol: str) -> bool:
    """Validate trading symbol format"""
    if not symbol or len(symbol) < 3 or len(symbol) > 20:
        return False
    
    # Allow only alphanumeric characters
    return symbol.replace('/', '').isalnum()

# Global instances
api_key_auth = APIKeyAuth()
jwt_auth = None  # Will be initialized with secret key
