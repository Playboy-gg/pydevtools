"""
PyDevTools - A comprehensive utility module for Python developers
Version: 1.0.0
"""

import sys
import time
import inspect
import functools
import cProfile
import pstats
import io
import json
import csv
import pickle
import hashlib
import logging
import traceback
import datetime
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union, Tuple, TypeVar
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, Counter
from contextlib import contextmanager

# Type variable for generic decorators
F = TypeVar('F', bound=Callable[..., Any])

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TimeUnit(Enum):
    """Time units for performance measurement"""
    NANOSECONDS = 'ns'
    MICROSECONDS = 'μs'
    MILLISECONDS = 'ms'
    SECONDS = 's'
    MINUTES = 'min'


@dataclass
class PerformanceStats:
    """Data class for performance statistics"""
    function_name: str
    total_time: float
    average_time: float
    call_count: int
    min_time: float
    max_time: float
    unit: TimeUnit = TimeUnit.MILLISECONDS


class Timer:
    """High precision timer for performance measurement"""
    
    def __init__(self, unit: TimeUnit = TimeUnit.MILLISECONDS):
        self.unit = unit
        self._start_time = None
        self._elapsed = 0
        self._conversion = {
            TimeUnit.NANOSECONDS: 1e9,
            TimeUnit.MICROSECONDS: 1e6,
            TimeUnit.MILLISECONDS: 1e3,
            TimeUnit.SECONDS: 1,
            TimeUnit.MINUTES: 1/60
        }
    
    def start(self):
        """Start the timer"""
        self._start_time = time.perf_counter()
        return self
    
    def stop(self):
        """Stop the timer and return elapsed time"""
        if self._start_time is None:
            raise ValueError("Timer not started")
        self._elapsed = time.perf_counter() - self._start_time
        return self.elapsed
    
    @property
    def elapsed(self):
        """Get elapsed time in the specified unit"""
        if self._start_time is None:
            return 0
        elapsed_time = time.perf_counter() - self._start_time
        return elapsed_time * self._conversion[self.unit]
    
    def reset(self):
        """Reset the timer"""
        self._start_time = None
        self._elapsed = 0
    
    @contextmanager
    def measure(self):
        """Context manager for timing code blocks"""
        self.start()
        try:
            yield
        finally:
            self.stop()


class Debugger:
    """Advanced debugging utilities"""
    
    @staticmethod
    def inspect_object(obj: Any, depth: int = 1) -> Dict[str, Any]:
        """
        Inspect any Python object and return its structure
        
        Args:
            obj: Object to inspect
            depth: Maximum recursion depth
            
        Returns:
            Dictionary containing object information
        """
        result = {
            'type': type(obj).__name__,
            'module': getattr(obj, '__module__', None),
            'attributes': {},
            'methods': [],
            'docstring': getattr(obj, '__doc__', None)
        }
        
        if depth > 0:
            # Get attributes
            for attr_name in dir(obj):
                if not attr_name.startswith('_'):
                    try:
                        attr_value = getattr(obj, attr_name)
                        if callable(attr_value):
                            result['methods'].append(attr_name)
                        else:
                            result['attributes'][attr_name] = type(attr_value).__name__
                    except:
                        result['attributes'][attr_name] = 'Inaccessible'
        
        return result
    
    @staticmethod
    def trace_execution(func: F) -> F:
        """
        Decorator to trace function execution with arguments and return values
        """
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            func_name = func.__name__
            args_str = str(args)[:100] + "..." if len(str(args)) > 100 else str(args)
            kwargs_str = str(kwargs)[:100] + "..." if len(str(kwargs)) > 100 else str(kwargs)
            
            logger.info(f"🚀 Calling {func_name} with args: {args_str}, kwargs: {kwargs_str}")
            
            try:
                result = func(*args, **kwargs)
                result_str = str(result)[:100] + "..." if len(str(result)) > 100 else str(result)
                logger.info(f"✅ {func_name} returned: {result_str}")
                return result
            except Exception as e:
                logger.error(f"❌ {func_name} raised {type(e).__name__}: {str(e)}")
                logger.debug(f"Traceback:\n{traceback.format_exc()}")
                raise
        
        return wrapper
    
    @staticmethod
    def interactive_debug(locals_dict: Dict[str, Any], globals_dict: Dict[str, Any]):
        """
        Start an interactive debugging session with access to local and global variables
        """
        import code
        
        # Combine local and global namespaces
        namespace = {**globals_dict, **locals_dict}
        
        # Add utility functions to namespace
        namespace['inspect'] = Debugger.inspect_object
        namespace['pprint'] = lambda x: print(json.dumps(x, indent=2, default=str))
        
        # Start interactive console
        console = code.InteractiveConsole(namespace)
        console.interact(
            banner="\n🔧 PyDevTools Interactive Debugger\n"
                   "Available variables: locals() and globals()\n"
                   "Use 'inspect(obj)' to examine objects\n"
                   "Use 'pprint(obj)' to pretty print\n"
                   "Type 'exit()' to quit\n",
            exitmsg="Exiting debugger"
        )


class PerformanceMonitor:
    """Performance monitoring and profiling utilities"""
    
    def __init__(self):
        self._function_stats = defaultdict(list)
        self._enabled = True
    
    def measure_performance(self, func: F) -> F:
        """
        Decorator to measure function performance
        
        Args:
            func: Function to monitor
            
        Returns:
            Decorated function
        """
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not self._enabled:
                return func(*args, **kwargs)
            
            timer = Timer()
            timer.start()
            result = func(*args, **kwargs)
            elapsed = timer.stop()
            
            self._function_stats[func.__name__].append(elapsed)
            
            # Log if execution is slow
            if elapsed > 100:  # More than 100ms
                logger.warning(f"⚠️ Slow execution detected: {func.__name__} took {elapsed:.2f}ms")
            
            return result
        
        return wrapper
    
    def get_stats(self, func_name: Optional[str] = None) -> Dict[str, PerformanceStats]:
        """
        Get performance statistics for functions
        
        Args:
            func_name: Optional specific function name
            
        Returns:
            Dictionary of performance statistics
        """
        stats = {}
        
        if func_name:
            func_stats = self._function_stats.get(func_name, [])
            if func_stats:
                stats[func_name] = self._calculate_stats(func_name, func_stats)
        else:
            for name, times in self._function_stats.items():
                stats[name] = self._calculate_stats(name, times)
        
        return stats
    
    def _calculate_stats(self, func_name: str, times: List[float]) -> PerformanceStats:
        """Calculate performance statistics"""
        return PerformanceStats(
            function_name=func_name,
            total_time=sum(times),
            average_time=sum(times) / len(times),
            call_count=len(times),
            min_time=min(times),
            max_time=max(times)
        )
    
    def profile_function(self, func: Callable, *args, **kwargs) -> str:
        """
        Profile a function using cProfile and return formatted results
        
        Args:
            func: Function to profile
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Formatted profiling results
        """
        profiler = cProfile.Profile()
        profiler.enable()
        result = func(*args, **kwargs)
        profiler.disable()
        
        # Create string buffer for stats
        s = io.StringIO()
        ps = pstats.Stats(profiler, stream=s).sort_stats('cumulative')
        ps.print_stats(20)  # Top 20 lines
        
        return s.getvalue()
    
    def enable(self):
        """Enable performance monitoring"""
        self._enabled = True
    
    def disable(self):
        """Disable performance monitoring"""
        self._enabled = False
    
    def reset(self):
        """Reset all collected statistics"""
        self._function_stats.clear()


class DataValidator:
    """Data validation and type checking utilities"""
    
    @staticmethod
    def validate_type(value: Any, expected_type: Union[type, Tuple[type, ...]], 
                     name: str = "value") -> bool:
        """
        Validate that a value is of expected type
        
        Args:
            value: Value to validate
            expected_type: Expected type or tuple of types
            name: Name of the value for error messages
            
        Returns:
            True if valid, raises TypeError otherwise
        """
        if not isinstance(value, expected_type):
            raise TypeError(
                f"{name} must be of type {expected_type}, "
                f"got {type(value).__name__}"
            )
        return True
    
    @staticmethod
    def validate_range(value: Union[int, float], min_val: Optional[Union[int, float]] = None,
                      max_val: Optional[Union[int, float]] = None, name: str = "value") -> bool:
        """
        Validate that a value is within specified range
        
        Args:
            value: Value to validate
            min_val: Minimum value (inclusive)
            max_val: Maximum value (inclusive)
            name: Name of the value for error messages
            
        Returns:
            True if valid, raises ValueError otherwise
        """
        if min_val is not None and value < min_val:
            raise ValueError(f"{name} must be >= {min_val}, got {value}")
        if max_val is not None and value > max_val:
            raise ValueError(f"{name} must be <= {max_val}, got {value}")
        return True
    
    @staticmethod
    def validate_not_none(value: Any, name: str = "value") -> bool:
        """
        Validate that a value is not None
        
        Args:
            value: Value to validate
            name: Name of the value for error messages
            
        Returns:
            True if valid, raises ValueError otherwise
        """
        if value is None:
            raise ValueError(f"{name} cannot be None")
        return True
    
    @staticmethod
    def validate_list_items(lst: List[Any], item_type: type, name: str = "list") -> bool:
        """
        Validate that all items in a list are of specified type
        
        Args:
            lst: List to validate
            item_type: Expected type of list items
            name: Name of the list for error messages
            
        Returns:
            True if valid, raises TypeError otherwise
        """
        for i, item in enumerate(lst):
            if not isinstance(item, item_type):
                raise TypeError(
                    f"{name}[{i}] must be of type {item_type.__name__}, "
                    f"got {type(item).__name__}"
                )
        return True


class CacheManager:
    """Simple caching system with TTL support"""
    
    def __init__(self, ttl: int = 3600, max_size: int = 1000):
        """
        Initialize cache manager
        
        Args:
            ttl: Time to live in seconds
            max_size: Maximum number of cache entries
        """
        self.ttl = ttl
        self.max_size = max_size
        self._cache = {}
        self._timestamps = {}
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key not in self._cache:
            return None
        
        if time.time() - self._timestamps[key] > self.ttl:
            self.delete(key)
            return None
        
        return self._cache[key]
    
    def set(self, key: str, value: Any):
        """
        Set value in cache
        
        Args:
            key: Cache key
            value: Value to cache
        """
        # Evict oldest if cache is full
        if len(self._cache) >= self.max_size:
            oldest_key = min(self._timestamps, key=self._timestamps.get)
            self.delete(oldest_key)
        
        self._cache[key] = value
        self._timestamps[key] = time.time()
    
    def delete(self, key: str):
        """
        Delete key from cache
        
        Args:
            key: Cache key to delete
        """
        self._cache.pop(key, None)
        self._timestamps.pop(key, None)
    
    def clear(self):
        """Clear all cache entries"""
        self._cache.clear()
        self._timestamps.clear()
    
    def size(self) -> int:
        """
        Get current cache size
        
        Returns:
            Number of cache entries
        """
        return len(self._cache)
    
    def info(self) -> Dict[str, Any]:
        """
        Get cache information
        
        Returns:
            Dictionary with cache statistics
        """
        return {
            'size': self.size(),
            'max_size': self.max_size,
            'ttl': self.ttl,
            'keys': list(self._cache.keys())
        }


class FileUtils:
    """File and directory utility functions"""
    
    @staticmethod
    def ensure_directory(path: Union[str, Path]) -> Path:
        """
        Ensure directory exists, create if it doesn't
        
        Args:
            path: Directory path
            
        Returns:
            Path object of the directory
        """
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @staticmethod
    def safe_write(filepath: Union[str, Path], content: Union[str, bytes], 
                  backup: bool = True) -> bool:
        """
        Safely write to a file with optional backup
        
        Args:
            filepath: Path to file
            content: Content to write
            backup: Whether to create backup of existing file
            
        Returns:
            True if successful
        """
        filepath = Path(filepath)
        
        # Create backup if file exists
        if backup and filepath.exists():
            backup_path = filepath.with_suffix(f"{filepath.suffix}.bak")
            filepath.rename(backup_path)
        
        # Write content
        if isinstance(content, str):
            filepath.write_text(content, encoding='utf-8')
        else:
            filepath.write_bytes(content)
        
        return True
    
    @staticmethod
    def read_json(filepath: Union[str, Path]) -> Any:
        """
        Read JSON file with error handling
        
        Args:
            filepath: Path to JSON file
            
        Returns:
            Parsed JSON data
        """
        filepath = Path(filepath)
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    @staticmethod
    def write_json(filepath: Union[str, Path], data: Any, indent: int = 2) -> bool:
        """
        Write data to JSON file
        
        Args:
            filepath: Path to JSON file
            data: Data to write
            indent: JSON indentation
            
        Returns:
            True if successful
        """
        filepath = Path(filepath)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, default=str)
        return True
    
    @staticmethod
    def get_file_hash(filepath: Union[str, Path], algorithm: str = 'sha256') -> str:
        """
        Calculate file hash
        
        Args:
            filepath: Path to file
            algorithm: Hash algorithm to use
            
        Returns:
            Hexadecimal hash string
        """
        filepath = Path(filepath)
        hash_func = hashlib.new(algorithm)
        
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_func.update(chunk)
        
        return hash_func.hexdigest()


class CodeQuality:
    """Code quality and analysis utilities"""
    
    @staticmethod
    def analyze_function(func: Callable) -> Dict[str, Any]:
        """
        Analyze function for code quality metrics
        
        Args:
            func: Function to analyze
            
        Returns:
            Dictionary with analysis results
        """
        source = inspect.getsource(func)
        lines = source.split('\n')
        
        # Basic metrics
        analysis = {
            'name': func.__name__,
            'lines_of_code': len(lines),
            'has_docstring': func.__doc__ is not None,
            'parameters': list(inspect.signature(func).parameters.keys()),
            'is_async': inspect.iscoroutinefunction(func),
            'is_generator': inspect.isgeneratorfunction(func),
            'source_length': len(source)
        }
        
        # Complexity estimation (simple)
        complexity_indicators = ['for ', 'while ', 'if ', 'elif ', 'except ', 'with ']
        analysis['complexity_score'] = sum(
            1 for line in lines if any(indicator in line for indicator in complexity_indicators)
        )
        
        return analysis
    
    @staticmethod
    def check_circular_imports(module_name: str) -> List[str]:
        """
        Check for circular imports (basic detection)
        
        Args:
            module_name: Module to check
            
        Returns:
            List of potential circular imports
        """
        import sys
        import importlib
        
        circular = []
        try:
            module = sys.modules.get(module_name)
            if module:
                # Check module's __file__ attribute
                if hasattr(module, '__file__'):
                    with open(module.__file__, 'r') as f:
                        content = f.read()
                    
                    # Look for imports of the same module
                    import_patterns = [
                        f'import {module_name}',
                        f'from {module_name} import'
                    ]
                    
                    for pattern in import_patterns:
                        if pattern in content:
                            circular.append(f"Potential circular import: {pattern}")
        
        except Exception as e:
            logger.warning(f"Could not check circular imports: {e}")
        
        return circular


# Main utility class that aggregates all functionality
class PyDevTools:
    """Main class providing access to all PyDevTools functionality"""
    
    def __init__(self):
        self.debugger = Debugger()
        self.performance_monitor = PerformanceMonitor()
        self.validator = DataValidator()
        self.cache = CacheManager()
        self.file_utils = FileUtils()
        self.code_quality = CodeQuality()
        self.timer = Timer()
    
    # Shortcut methods for common operations
    def trace(self, func: F) -> F:
        """Shortcut for debugger.trace_execution"""
        return self.debugger.trace_execution(func)
    
    def measure(self, func: F) -> F:
        """Shortcut for performance_monitor.measure_performance"""
        return self.performance_monitor.measure_performance(func)
    
    def profile(self, func: Callable, *args, **kwargs) -> str:
        """Shortcut for performance_monitor.profile_function"""
        return self.performance_monitor.profile_function(func, *args, **kwargs)
    
    def inspect(self, obj: Any, depth: int = 1) -> Dict[str, Any]:
        """Shortcut for debugger.inspect_object"""
        return self.debugger.inspect_object(obj, depth)
    
    def validate(self, value: Any, expected_type: type, name: str = "value") -> bool:
        """Shortcut for validator.validate_type"""
        return self.validator.validate_type(value, expected_type, name)
    
    @contextmanager
    def time_block(self, name: str = "Code block"):
        """
        Context manager to time a code block
        
        Args:
            name: Name for the timed block
            
        Yields:
            Timer instance
        """
        timer = Timer()
        timer.start()
        try:
            yield timer
        finally:
            elapsed = timer.stop()
            logger.info(f"⏱️ {name} took {elapsed:.2f}ms")


# Create global instance for easy import
tools = PyDevTools()

# Export commonly used functions and classes
__all__ = [
    'tools',
    'PyDevTools',
    'Debugger',
    'PerformanceMonitor',
    'Timer',
    'TimeUnit',
    'PerformanceStats',
    'DataValidator',
    'CacheManager',
    'FileUtils',
    'CodeQuality',
    'trace_execution',
    'measure_performance',
    'validate_type',
    'interactive_debug',
    'profile_function'
]

# Convenience functions for quick imports
trace_execution = tools.trace
measure_performance = tools.measure
profile_function = tools.profile
validate_type = tools.validate
interactive_debug = Debugger.interactive_debug