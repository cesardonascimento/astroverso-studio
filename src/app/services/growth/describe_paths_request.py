import json

from app.models import GrowthAnalysis
from app.services.growth.describe_preferences import DescribePreferences


class DescribePathsRequest:
    def execute(self, analysis: GrowthAnalysis) -> str:
        context = {key: value for key, value in analysis.context.items() if key != "precedents_summary"}
        return "\n".join([
            f"Objetivos pedidos, um caminho para cada: {', '.join(analysis.goals)}.",
            f"O criador consegue publicar até {analysis.parameters.get('videos_per_week')} vídeos por semana, somando "
            "todas as contas.",
            "## Dados do studio", json.dumps(context, ensure_ascii=False),
            "## Precedentes pesquisados", analysis.context.get("precedents_summary", ""),
            json.dumps(analysis.precedents, ensure_ascii=False)]) + DescribePreferences().execute(analysis.preferences)
