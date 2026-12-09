"""Shared framework for observable state + config/meta runtime support."""

from .observable import ObservableStateMixin, ObservableDict, ObservableList, Transaction, StateEvent
from .config_manager import ConfigManager, ConfigDefaults
from .meta import TagRegistry, PathRegistry, SearchIndex
from .framework import SharedFramework
from .pathing import PathEngine, PathToken
from .api import SharedFrameworkAPI
from .implementation_guide import ImplementationGuide, ComponentGuide, UsageExample, Caveat
from .usage_tutorial import SharedFrameworkTutorial
from .project_integration_example import WorkspaceProjectIntegrationExample
from .dashboard_generator import ProjectDashboardGenerator, generate_project_dashboard
from .bootstrap import ProjectBootstrapConfig, SharedFrameworkBootstrapper, bootstrap_new_project
from .regex_builder import synthesize_regex, regex_from_examples
from .json_shape import build_shape, build_merged_shape
from .logging_system import LoggingManager, default_logging_config
from .logging_hooks import LoggingHooks

__all__ = [
    "ObservableStateMixin",
    "ObservableDict",
    "ObservableList",
    "Transaction",
    "StateEvent",
    "ConfigManager",
    "ConfigDefaults",
    "TagRegistry",
    "PathRegistry",
    "SearchIndex",
    "PathEngine",
    "PathToken",
    "SharedFramework",
    "SharedFrameworkAPI",
    "ImplementationGuide",
    "ComponentGuide",
    "UsageExample",
    "Caveat",
    "SharedFrameworkTutorial",
    "WorkspaceProjectIntegrationExample",
    "ProjectDashboardGenerator",
    "generate_project_dashboard",
    "ProjectBootstrapConfig",
    "SharedFrameworkBootstrapper",
    "bootstrap_new_project",
    "synthesize_regex",
    "regex_from_examples",
    "build_shape",
    "build_merged_shape",
    "LoggingManager",
    "LoggingHooks",
    "default_logging_config",
]
