from app.algorithms.thumbnails.base import ThumbnailAlgorithm
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout
from app.algorithms.thumbnails.quadros.steps.compose_variants import ComposeVariants
from app.algorithms.thumbnails.quadros.steps.edit_variant import EditVariant
from app.algorithms.thumbnails.quadros.steps.judge_variants import JudgeVariants
from app.algorithms.thumbnails.quadros.steps.revise_variant import ReviseVariant
from app.algorithms.thumbnails.shared.steps import AnalyzeVideo, CutoutTakes, FetchSource, PickTakes, TranscribeVideo

QUADROS = ThumbnailAlgorithm(
    id="quadros",
    name="Quadros do vídeo",
    description="Monta a thumb com quadros reais do vídeo: a pessoa recortada no momento mais expressivo, o fundo, "
                "o texto chamariz e o logo do canal.",
    layout=QuadrosLayout,
    steps=[FetchSource, TranscribeVideo, AnalyzeVideo, PickTakes, CutoutTakes, ComposeVariants, JudgeVariants],
    revisions=[EditVariant, ReviseVariant],
)
