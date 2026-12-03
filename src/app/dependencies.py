from dataclasses import dataclass
from functools import lru_cache

from botocore.client import BaseClient

from app.ai.claude import GenerateStructured
from app.ai.cutout import CutoutChoice, RemoveBackground, ResolveCutoutModel
from app.ai.whisper import ResolveWhisperModel, TranscribeAudio, WhisperChoice, WhisperHardware
from app.config import settings
from app.services.settings import studio_settings
from app.lib.media_providers import DownloadMedia, FetchProviderSample, SearchProvider
from app.lib.web_media import FindPageMedia
from app.lib.s3 import (CopyObject, CreateFolder, DeleteObject, DeleteTree, DownloadFile, ListFolder, ListObjects,
                        MoveTree, ReadObject, UploadFile, s3_client)
from app.lib.hardware import DetectCores, DetectGpu, DetectMemory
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
    return DownloadVideo(settings().youtube_cookies_file)


@lru_cache
def whisper_choices() -> tuple[WhisperChoice, WhisperChoice]:
    config = settings()
    gpu = DetectGpu().execute()
    hardware = WhisperHardware(gpu.free_mb if gpu else None, gpu.capability if gpu else None,
                               DetectMemory().execute(), DetectCores().execute())
    resolver = ResolveWhisperModel()
    return (resolver.execute(config.whisper_model, config.whisper_device, config.whisper_compute_type, hardware),
            resolver.execute(config.whisper_model, "cpu", config.whisper_compute_type, hardware))


def transcribe_audio() -> TranscribeAudio:
    choice, fallback = whisper_choices()
    return TranscribeAudio(choice, fallback)


@lru_cache
def cutout_choice() -> CutoutChoice:
    config = settings()
    gpu = DetectGpu().execute()
    return ResolveCutoutModel().execute(config.cutout_model, config.cutout_device, gpu.free_mb if gpu else None,
                                        DetectMemory().execute())


def remove_background() -> RemoveBackground:
    choice = cutout_choice()
    return RemoveBackground(choice.model, choice.device)


def generate_structured() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.llm_model)


def study_generator(model: str, effort: str) -> GenerateStructured:
    return GenerateStructured(studio_settings().anthropic_api_key, model, effort)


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
    return GenerateStructured(config.anthropic_api_key, config.acervo_model, "low", 8000)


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
    return GenerateStructured(config.anthropic_api_key, config.study_model, "medium", 16000)


def download_media() -> DownloadMedia:
    return DownloadMedia()


def page_media() -> FindPageMedia:
    return FindPageMedia()
