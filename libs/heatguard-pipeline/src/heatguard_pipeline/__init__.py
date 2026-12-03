"""Wires cameras, vision, layers, fusion and visualization into one system (no UI)."""

from heatguard_pipeline.builder import build_system, check_models
from heatguard_pipeline.camera_loop import (
    CameraAnalyzer,
    CameraResult,
    CameraWorker,
    FrameAnalysis,
    Models,
    SharedState,
)
from heatguard_pipeline.config import (
    AnalysisConfig,
    OutputConfig,
    ScoringConfig,
    SystemConfig,
    load_system_config,
)
from heatguard_pipeline.sinks import CSV_HEADER, write_sessions_csv
from heatguard_pipeline.system import CameraStatus, SystemPipeline

__version__ = "0.1.0"

__all__ = [
    "CSV_HEADER",
    "AnalysisConfig",
    "CameraAnalyzer",
    "CameraResult",
    "CameraStatus",
    "CameraWorker",
    "FrameAnalysis",
    "Models",
    "OutputConfig",
    "ScoringConfig",
    "SharedState",
    "SystemConfig",
    "SystemPipeline",
    "build_system",
    "check_models",
    "load_system_config",
    "write_sessions_csv",
]
