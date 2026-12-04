from app.algorithms.base import Step, StepContext
from app.algorithms.corte.ensure_local_original import EnsureLocalOriginal
from app.algorithms.corte.files import render_dir, video_key
from app.algorithms.corte.load_transcript import LoadTranscript
from app.algorithms.corte.parameters import cut_parameters
from app.algorithms.corte.remove_silences import RemoveSilences
from app.algorithms.corte.render_settings import ResolveRenderSettings
from app.dependencies import upload_file
from app.lib.ffmpeg import RenderVerticalCut
from app.lib.media import Segment
from app.services.catalog import GetNetwork, GetSubtitlePreset
from app.services.settings import studio_settings
from app.services.tools import TOOLS_STATE, ResolveEncoder


class RenderCut(Step):
    name = "render"
    label = "Render"

    def execute(self, context: StepContext) -> str:
        output, generation = context.output, context.generation
        version = output.versions[-1]
        settings = ResolveRenderSettings().execute(GetNetwork().execute(output.network), output.options, version.plan)
        preset = GetSubtitlePreset().execute(settings["subtitle_preset"])
        parameters = cut_parameters(generation.parameters)
        words = LoadTranscript().execute(generation, context.workspace)
        planned = [Segment(item["start"], item["end"]) for item in version.plan["segments"]]
        segments = RemoveSilences().execute(planned, words, parameters["remove_silences"])
        removed = sum(item.duration for item in planned) - sum(item.duration for item in segments)
        encoder = ResolveEncoder(TOOLS_STATE).execute(studio_settings().render_encoder)
        cut = RenderVerticalCut(preset.style, encoder).execute(
            EnsureLocalOriginal().execute(generation, context.workspace), segments, words,
            render_dir(context.workspace, output.id, version.version),
            version.plan.get("hook_text", ""), settings["layout"], settings, parameters["speed"])
        version.video_key = upload_file().execute(cut.path, video_key(output.id, version.version), "video/mp4")
        version.duration_s = round(cut.duration, 2)
        version.render_report = {"layout": cut.layout, "subtitle_preset": preset.name,
                                 "subtitle_events": cut.subtitle_events, "parameters": parameters,
                                 "silence_removed_s": round(removed, 2), "encoder": encoder}
        speed = f", {parameters['speed']:g}x" if parameters["speed"] != 1 else ""
        silence = f", {removed:.1f} s de silêncio cortados" if removed > 0 else ""
        return f"{cut.duration:.0f} s, layout {cut.layout}, legenda {preset.name}, {encoder}{speed}{silence}"
