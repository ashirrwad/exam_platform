from typing import Dict, Type, TypeVar, Any, Optional
from functools import lru_cache
import inspect

from app.core.config import settings
from app.core.logging import app_logger

T = TypeVar('T')

class DIContainer:
    """Dependency Injection Container"""
    
    def __init__(self):
        self._services: Dict[Type, Any] = {}
        self._singletons: Dict[Type, Any] = {}
        self._factories: Dict[Type, callable] = {}
        self._transient_types: set = set()
    
    def register_singleton(self, interface: Type[T], implementation: Type[T]) -> None:
        """Register a service as singleton"""
        self._services[interface] = implementation
        app_logger.info(f"Registered singleton: {interface.__name__} -> {implementation.__name__}")
    
    def register_transient(self, interface: Type[T], implementation: Type[T]) -> None:
        """Register a service as transient (new instance each time)"""
        self._services[interface] = implementation
        self._transient_types.add(interface)
        app_logger.info(f"Registered transient: {interface.__name__} -> {implementation.__name__}")
    
    def register_factory(self, interface: Type[T], factory: callable) -> None:
        """Register a factory function for creating instances"""
        self._factories[interface] = factory
        app_logger.info(f"Registered factory: {interface.__name__}")
    
    def register_instance(self, interface: Type[T], instance: T) -> None:
        """Register a pre-created instance"""
        self._singletons[interface] = instance
        app_logger.info(f"Registered instance: {interface.__name__}")
    
    def get(self, interface: Type[T]) -> T:
        """Get service instance by interface"""
        # Check if we have a pre-created instance
        if interface in self._singletons:
            return self._singletons[interface]
        
        # Check if we have a factory
        if interface in self._factories:
            instance = self._factories[interface]()
            # Cache singletons but not transient types
            if interface not in self._transient_types:
                self._singletons[interface] = instance
            return instance
        
        # Check if we have a registered implementation
        if interface in self._services:
            implementation = self._services[interface]
            instance = self._create_instance(implementation)
            
            # Cache singletons but not transient types
            if interface not in self._transient_types:
                self._singletons[interface] = instance
            
            return instance
        
        raise ValueError(f"Service not registered: {interface.__name__}")
    
    def _create_instance(self, implementation: Type[T]) -> T:
        """Create instance with dependency injection"""
        # Get constructor parameters
        signature = inspect.signature(implementation.__init__)
        parameters = signature.parameters
        
        # Skip 'self' parameter
        param_names = [name for name in parameters.keys() if name != 'self']
        
        if not param_names:
            # No dependencies
            return implementation()
        
        # Resolve dependencies
        kwargs = {}
        for param_name in param_names:
            param = parameters[param_name]
            param_type = param.annotation
            
            if param_type == inspect.Parameter.empty:
                raise ValueError(f"Parameter {param_name} in {implementation.__name__} has no type annotation")
            
            # Try to resolve the dependency
            try:
                kwargs[param_name] = self.get(param_type)
            except ValueError:
                # If dependency can't be resolved and has default value, use default
                if param.default != inspect.Parameter.empty:
                    kwargs[param_name] = param.default
                else:
                    raise ValueError(f"Cannot resolve dependency {param_type.__name__} for {implementation.__name__}")
        
        return implementation(**kwargs)
    
    def clear(self) -> None:
        """Clear all registrations and cached instances"""
        self._services.clear()
        self._singletons.clear()
        self._factories.clear()
        self._transient_types.clear()
        app_logger.info("DI Container cleared")

# Global DI container instance
container = DIContainer()

# Dependency injection decorators
def inject(interface: Type[T]) -> T:
    """Dependency injection decorator/function"""
    return container.get(interface)

def singleton(interface: Type[T]):
    """Decorator to register a class as singleton implementation"""
    def decorator(implementation: Type[T]):
        container.register_singleton(interface, implementation)
        return implementation
    return decorator

def transient(interface: Type[T]):
    """Decorator to register a class as transient implementation"""
    def decorator(implementation: Type[T]):
        container.register_transient(interface, implementation)
        return implementation
    return decorator

def factory(interface: Type[T]):
    """Decorator to register a function as factory"""
    def decorator(factory_func: callable):
        container.register_factory(interface, factory_func)
        return factory_func
    return decorator

# FastAPI dependency provider
class Provide:
    """FastAPI dependency provider"""
    
    def __init__(self, interface: Type[T]):
        self.interface = interface
    
    def __call__(self) -> T:
        return container.get(self.interface)

# Utility functions for service resolution
def get_service(interface: Type[T]) -> T:
    """Get service from container"""
    return container.get(interface)

def register_service(interface: Type[T], implementation: Type[T], singleton: bool = True) -> None:
    """Register service in container"""
    if singleton:
        container.register_singleton(interface, implementation)
    else:
        container.register_transient(interface, implementation)

# Configuration-based service registration
def setup_services():
    """Setup services based on configuration"""
    from app.services.implementations import (
        UserService, TestService, SubmissionService,
        ResultService, PredictionService, CacheService,
        NotificationService, ScoringService
    )
    from app.services.interfaces import (
        IUserService, ITestService, ISubmissionService,
        IResultService, IPredictionService, ICacheService,
        INotificationService, IScoringService
    )
    
    # Register core services
    register_service(IUserService, UserService)
    register_service(ITestService, TestService)
    register_service(ISubmissionService, SubmissionService)
    register_service(IResultService, ResultService)
    register_service(IPredictionService, PredictionService)
    register_service(IScoringService, ScoringService)
    
    # Register infrastructure services
    if settings.redis_url:
        register_service(ICacheService, CacheService)
    
    # Register notification service (mock implementation)
    register_service(INotificationService, NotificationService)
    
    app_logger.info("Services registered in DI container")

# Context manager for scoped dependencies
class ServiceScope:
    """Context manager for scoped service lifetime"""
    
    def __init__(self):
        self._scoped_services: Dict[Type, Any] = {}
        self._original_singletons: Dict[Type, Any] = {}
    
    def __enter__(self):
        # Backup original singletons
        self._original_singletons = container._singletons.copy()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Restore original singletons
        container._singletons = self._original_singletons
        self._scoped_services.clear()
    
    def get_scoped(self, interface: Type[T]) -> T:
        """Get service within this scope"""
        if interface in self._scoped_services:
            return self._scoped_services[interface]
        
        instance = container.get(interface)
        self._scoped_services[interface] = instance
        return instance

# Service health check
async def check_service_health() -> Dict[str, bool]:
    """Check health of all registered services"""
    health_status = {}
    
    for interface, instance in container._singletons.items():
        try:
            if hasattr(instance, 'health_check'):
                health_status[interface.__name__] = await instance.health_check()
            else:
                health_status[interface.__name__] = True
        except Exception as e:
            health_status[interface.__name__] = False
            app_logger.error(f"Health check failed for {interface.__name__}: {str(e)}")
    
    return health_status