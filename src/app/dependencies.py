from dataclasses import dataclass

from botocore.client import BaseClient

from app.ai.claude import GenerateStructured
from app.ai.cutout import RemoveBackground
from app.ai.image_api import IMAGE_APIS, ImageApi
from app.ai.imagegen import EditImage, GenerateImage, UpscaleImage
from app.ai.tts import ElevenLabsVoice, LocalVoice
from app.ai.segment import SegmentObjects
from app.ai.transcribe import TranscribeAudio
from app.config import settings
from app.lib.database import open_session
from app.services.settings import studio_settings
from app.lib.media_providers import DownloadMedia, FetchProviderSample, SearchProvider
from app.lib.web_media import FindPageMedia
from app.lib.s3 import (CopyObject, CreateFolder, DeleteObject, DeleteTree, DownloadFile, ListFolder, ListObjects,
                        MoveTree, ReadObject, UploadFile, s3_client)
from app.lib.tools import CheckTool, TakeGpu, Tool, ToolStatus
from app.lib.ffmpeg import VideoToolRunner, use_runner
from app.services.costs import CheckSpending
from app.lib.trends import FetchNewsHeadlines, FetchNewsSearch, FetchSearchTrends, FetchWikipediaTop
from app.lib.webdav import WebdavConnection
from app.lib.youtube import DownloadVideo, FetchPopularVideos, SearchVideos


def storage_client() -> BaseClient:
    config = settings()
    return s3_client(config.s3_endpoint, config.s3_access_key, config.s3_secret_key)


def upload_file() -> UploadFile:
    return UploadFile(storage_client(), settings().s3_bucket)


def download_file() -> DownloadFile:
    return DownloadFile(storage_client(), settings().s3_bucket)


def list_objects() -> ListObjects:
    return ListObjects(storage_client(), settings().s3_bucket)


def read_object() -> ReadObject:
    return ReadObject(storage_client(), settings().s3_bucket)


def copy_object() -> CopyObject:
    return CopyObject(storage_client(), settings().s3_bucket)


def delete_object() -> DeleteObject:
    return DeleteObject(storage_client(), settings().s3_bucket)


def download_video() -> DownloadVideo:
    return DownloadVideo(settings().download_url, settings().youtube_cookies_file)


def tools() -> list[Tool]:
    config = settings()
    return [Tool("transcribe", "Transcrição", config.transcribe_url, uses_gpu=True),
            Tool("cutout", "Recorte de pessoas", config.cutout_url, uses_gpu=True),
            Tool("segment", "Recorte de objetos", config.segment_url, uses_gpu=True),
            Tool("imagegen", "Imagem (edição e upscale)", config.imagegen_url, uses_gpu=True),
            Tool("tts", "Voz (Qwen3-TTS)", config.tts_url, uses_gpu=True),
            Tool("video", "Vídeo (FFmpeg)", config.video_url, uses_gpu=False),
            Tool("download", "Download (yt-dlp)", config.download_url, uses_gpu=False)]


def tool_statuses() -> list[ToolStatus]:
    return [CheckTool().execute(tool) for tool in tools()]


def take_gpu_for(name: str):
    return lambda: TakeGpu(tools()).execute(name)


def use_video_tool() -> None:
    use_runner(VideoToolRunner(settings().video_url))


def transcribe_audio() -> TranscribeAudio:
    return TranscribeAudio(settings().transcribe_url, take_gpu_for("transcribe"))


def remove_background() -> RemoveBackground:
    return RemoveBackground(settings().cutout_url, take_gpu_for("cutout"))


def segment_objects() -> SegmentObjects:
    return SegmentObjects(settings().segment_url, take_gpu_for("segment"))


def image_editor() -> EditImage:
    return EditImage(settings().imagegen_url, take_gpu_for("imagegen"))


def image_generator() -> GenerateImage:
    return GenerateImage(settings().imagegen_url, take_gpu_for("imagegen"))


def image_upscaler() -> UpscaleImage:
    return UpscaleImage(settings().imagegen_url, take_gpu_for("imagegen"))


def local_voice() -> LocalVoice:
    return LocalVoice(settings().tts_url, take_gpu_for("tts"))


def elevenlabs_voice() -> ElevenLabsVoice:
    return ElevenLabsVoice(studio_settings().elevenlabs_api_key)


def image_api() -> ImageApi | None:
    config = studio_settings()
    option = IMAGE_APIS.get(config.image_api)
    keys = {"nano-banana": config.gemini_api_key}
    if option is None or not keys.get(config.image_api):
        return None
    model = config.image_api_model if config.image_api_model in option.models else next(iter(option.models))
    return option.build(keys[config.image_api], model)


def spending_guard() -> None:
    with open_session(settings().database_url) as session:
        CheckSpending(session, studio_settings().monthly_budget_usd).execute()


def generate_structured() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.cut_model, guard=spending_guard)


def thumbnail_generator() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.thumbnail_model, guard=spending_guard)


def study_generator(model: str, effort: str, batch: bool = False) -> GenerateStructured:
    return GenerateStructured(studio_settings().anthropic_api_key, model, effort, batch=batch, guard=spending_guard)


def webdav_connection() -> WebdavConnection | None:
    config = studio_settings()
    if not config.webdav_url:
        return None
    return WebdavConnection(config.webdav_url, config.webdav_user, config.webdav_password)


@dataclass(frozen=True)
class AcervoStorage:
    root: str
    list_folder: ListFolder
    read_file: ReadObject
    upload_file: UploadFile
    make_folder: CreateFolder
    move: MoveTree
    delete: DeleteTree
    download: DownloadFile


def acervo_storage() -> AcervoStorage:
    root = studio_settings().acervo_dir.strip("/")
    client, bucket = storage_client(), settings().s3_bucket
    return AcervoStorage(root, ListFolder(client, bucket), ReadObject(client, bucket), UploadFile(client, bucket),
                         CreateFolder(client, bucket), MoveTree(client, bucket), DeleteTree(client, bucket),
                         DownloadFile(client, bucket))


def acervo_describer() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.acervo_model, "low", 8000, guard=spending_guard)


def search_trends() -> FetchSearchTrends:
    return FetchSearchTrends()


def news_headlines() -> FetchNewsHeadlines:
    return FetchNewsHeadlines()


def news_search() -> FetchNewsSearch:
    return FetchNewsSearch()


def video_search() -> SearchVideos | None:
    api_key = studio_settings().youtube_api_key
    return SearchVideos(api_key) if api_key else None


def wikipedia_top() -> FetchWikipediaTop:
    return FetchWikipediaTop()


def popular_videos() -> FetchPopularVideos | None:
    api_key = studio_settings().youtube_api_key
    return FetchPopularVideos(api_key) if api_key else None


def search_provider() -> SearchProvider:
    return SearchProvider()


def provider_sample() -> FetchProviderSample:
    return FetchProviderSample()


def provider_assistant() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.study_model, "medium", 16000, guard=spending_guard)


def download_media() -> DownloadMedia:
    return DownloadMedia()


def page_media() -> FindPageMedia:
    return FindPageMedia()
