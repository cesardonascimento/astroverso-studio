from dataclasses import dataclass

import numpy
from PIL import Image

from segment_service.keep_model import KeepModel
from segment_service.resolve_model import SegmentChoice

TASK = "<CAPTION_TO_PHRASE_GROUNDING>"
MAX_NEW_TOKENS = 256
BEAMS = 3
MIN_AREA = 0.002
WHOLE_IMAGE = 0.8
MIN_FILL = 0.35


class NothingFound(LookupError):
    pass


class FillsTheImage(LookupError):
    pass


@dataclass
class Models:
    detector_processor: object
    detector: object
    segmenter_processor: object
    segmenter: object
    device: str
    dtype: object


@dataclass
class Segment:
    image: Image.Image
    box: tuple[int, int, int, int]
    score: float


def load_models(key: tuple) -> Models:
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration, Sam2Model, Sam2Processor
    detector, segmenter, device, precision = key
    dtype = getattr(torch, precision)
    return Models(AutoProcessor.from_pretrained(detector),
                  Florence2ForConditionalGeneration.from_pretrained(detector, dtype=dtype).to(device).eval(),
                  Sam2Processor.from_pretrained(segmenter),
                  Sam2Model.from_pretrained(segmenter).to(device).eval(), device, dtype)


def find_box(models: Models, image: Image.Image, query: str) -> list[float] | None:
    import torch
    inputs = models.detector_processor(text=TASK + query, images=image, return_tensors="pt")
    inputs = inputs.to(models.device, models.dtype)
    with torch.inference_mode():
        ids = models.detector.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, num_beams=BEAMS)
    text = models.detector_processor.batch_decode(ids, skip_special_tokens=False)[0]
    boxes = models.detector_processor.post_process_generation(text, task=TASK, image_size=image.size)[TASK]["bboxes"]
    if not boxes:
        return None
    return max(boxes, key=lambda box: (box[2] - box[0]) * (box[3] - box[1]))


def cut_box(models: Models, image: Image.Image, box: list[float]) -> tuple[numpy.ndarray, float]:
    import torch
    inputs = models.segmenter_processor(images=image, input_boxes=[[box]], return_tensors="pt").to(models.device)
    with torch.inference_mode():
        output = models.segmenter(**inputs, multimask_output=False)
    masks = models.segmenter_processor.post_process_masks(output.pred_masks.cpu(), inputs["original_sizes"])[0]
    return masks[0, 0].numpy(), float(output.iou_scores.flatten()[0])


def segment(models: Models, image: Image.Image, query: str) -> Segment:
    picture = image.convert("RGB")
    box = find_box(models, picture, query)
    if box is None:
        raise NothingFound(f"nada encontrado para \"{query}\"")
    box_area = (box[2] - box[0]) * (box[3] - box[1]) / (picture.width * picture.height)
    if box_area >= WHOLE_IMAGE:
        raise FillsTheImage(f"\"{query}\" ocupa {box_area:.0%} da imagem: use a imagem inteira")
    mask, score = cut_box(models, picture, box)
    if mask.mean() < MIN_AREA:
        raise NothingFound(f"\"{query}\" ficou pequeno demais para recortar")
    left, top, right, bottom = (round(value) for value in box)
    fill = float(mask[top:bottom, left:right].mean()) if right > left and bottom > top else 0.0
    if fill < MIN_FILL:
        raise NothingFound(f"o recorte de \"{query}\" saiu em pedaços ({fill:.0%} da caixa)")
    cutout = picture.convert("RGBA")
    cutout.putalpha(Image.fromarray((mask * 255).astype("uint8")))
    bounds = cutout.getchannel("A").getbbox()
    return Segment(cutout.crop(bounds), bounds, score)


class SegmentObjects:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, image: Image.Image, query: str, choice: SegmentChoice) -> Segment:
        key = (choice.detector, choice.segmenter, choice.device, choice.precision)
        return self.keeper.execute(key, lambda models: segment(models, image, query))
