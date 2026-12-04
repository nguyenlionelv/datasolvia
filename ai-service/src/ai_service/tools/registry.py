from types import MappingProxyType

from ai_service.tools.data_profiler import DataProfiler
from ai_service.tools.schema_recommender import SchemaRecommender
from ai_service.tools.statistical_tester import StatisticalTester
from ai_service.tools.outlier_detector import OutlierDetector
from ai_service.tools.visualization import Visualization
from ai_service.tools.data_splitter import DataSplitter
from ai_service.tools.data_cleaner import DataCleaner
from ai_service.tools.feature_generator import FeatureGenerator
from ai_service.tools.data_comparator import DataComparator
from ai_service.tools.data_exporter import DataExporter
from ai_service.tools.python_executor import PythonExecutorTool
from ai_service.tools.base_tool import failure


class ToolRegistry:
    def __init__(self, runtime):
        self.runtime = runtime
        classes = (DataProfiler, SchemaRecommender, StatisticalTester, OutlierDetector, Visualization, DataSplitter, DataCleaner, FeatureGenerator, DataComparator, DataExporter, PythonExecutorTool)
        self.tools = MappingProxyType({tool.name: tool(runtime) for tool in classes})

    def definitions(self, context):
        return [
            tool.definition() for tool in self.tools.values()
            if tool.required_capabilities <= context.capabilities
            and ("transform_data" not in tool.required_capabilities or context.mode == "preparation")
        ]

    async def execute(self, name, arguments, *, context):
        tool = self.tools.get(name)
        if tool is None:
            return failure(name or "unknown_tool", context, "UNKNOWN_TOOL", "Tool chưa được đăng ký.")
        return await tool.execute(arguments, context=context)
