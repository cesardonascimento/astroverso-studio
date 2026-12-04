from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import FinishLayer, LabelLayer, ShapeLayer, TextLayer

FINISHES = {
    "vivid": FinishLayer(contrast=1.08, saturation=1.18, vignette=0.35, sharpen=0.6),
    "natural": FinishLayer(contrast=1.03, saturation=1.05, vignette=0.15, sharpen=0.4),
}
ON_TOP = (TextLayer, LabelLayer, ShapeLayer)


class FinishLayers:
    def execute(self, look: ThumbnailLook, layers: list) -> list:
        finish = FINISHES.get(look.setting("finish", "vivid"))
        if finish is None:
            return layers
        first_on_top = next((index for index, layer in enumerate(layers) if isinstance(layer, ON_TOP)), len(layers))
        return [*layers[:first_on_top], finish, *layers[first_on_top:]]
