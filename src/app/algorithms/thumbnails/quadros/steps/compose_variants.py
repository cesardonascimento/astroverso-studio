from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.build_material import BuildQuadrosMaterial
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout
from app.algorithms.thumbnails.shared import ResolveLook
from app.algorithms.thumbnails.shared.files import item_at
from app.algorithms.thumbnails.shared.render_variant import RenderVariant
from app.algorithms.thumbnails.shared.save_version import SaveVersion
from app.models import VersionKind


class ComposeVariants(ThumbnailStep):
    name = "compose"
    label = "Composição"
    tool = "imagegen"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        look = ResolveLook().execute(thumbnail.look)
        number = thumbnail.current_version + 1
        backgrounds = thumbnail.analysis.get("backgrounds") or []
        subjects = thumbnail.analysis.get("subjects") or []
        variants = []
        for index, (plan, takes) in enumerate(zip(thumbnail.analysis["variants"], thumbnail.analysis["takes"])):
            fallback = item_at(backgrounds, index)
            label = plan.get("label", "")
            material, background = BuildQuadrosMaterial(context).execute(index, plan["text"], takes,
                                                                          plan.get("background_query", ""), fallback,
                                                                          label, plan.get("object_en", ""),
                                                                          plan.get("image_prompt", ""),
                                                                          item_at(subjects, index),
                                                                          plan.get("bank_query", ""),
                                                                          plan.get("scene", ""))
            variant = {"text": plan["text"], "label": label, "object_en": plan.get("object_en", ""),
                       "image_prompt": plan.get("image_prompt", ""), "takes": takes,
                       "background": background}
            variants.append(RenderVariant().execute(thumbnail, number, index, look, QuadrosLayout(), material,
                                                    variant))
        SaveVersion(context.session).execute(thumbnail, variants, VersionKind.INITIAL)
        return f"{len(variants)} variante(s)"
