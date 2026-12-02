from dataclasses import dataclass
from functools import lru_cache

from botocore.client import BaseClient

from app.ai.claude import GenerateStructured
from app.ai.cutout import CutoutChoice, RemoveBackground, ResolveCutoutModel
from app.ai.whisper import TranscribeAudio
from app.config import settings
from app.services.settings import studio_settings
from app.lib.media_providers import DownloadMedia, FetchProviderSample, SearchProvider
from app.lib.web_media import FindPageMedia
from app.lib.s3 import (CopyObject, CreateFolder, DeleteObject, DeleteTree, DownloadFile, ListFolder, MoveTree,
                        ReadObject, UploadFile, s3_client)
from app.lib.hardware import DetectGpu, DetectMemory
from app.lib.trends import FetchNewsHeadlines, FetchSearchTrends, FetchWikipediaTop
from app.lib.webdav import (DeleteFromWebdav, DownloadFromWebdav, EnsureFolder, ListWebdavFolder, MoveOnWebdav,
                            ReadWebdavFile, UploadToWebdav, WebdavConnection)
from app.lib.youtube import DownloadVideo, FetchPopularVideos


def storage_client() -> BaseClient:
    config = settings()
    return s3_client(config.s3_endpoint, config.s3_access_key, config.s3_secret_key)


def upload_file() -> UploadFile:
    return UploadFile(storage_client(), settings().s3_bucket)


def download_file() -> DownloadFile:
    return DownloadFile(storage_client(), settings().s3_bucket)


def read_object() -> ReadObject:
    return ReadObject(storage_client(), settings().s3_bucket)


def copy_object() -> CopyObject:
    return CopyObject(storage_client(), settings().s3_bucket)


def delete_object() -> DeleteObject:
    return DeleteObject(storage_client(), settings().s3_bucket)


def download_video() -> DownloadVideo:
    return DownloadVideo(settings().youtube_cookies_file)


def transcribe_audio() -> TranscribeAudio:
    config = settings()
    return TranscribeAudio(config.whisper_model, config.whisper_device, config.whisper_compute_type)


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
    list_folder: ListFolder | ListWebdavFolder
    read_file: ReadObject | ReadWebdavFile
    upload_file: UploadFile | UploadToWebdav
    make_folder: CreateFolder | EnsureFolder
    move: MoveTree | MoveOnWebdav
    delete: DeleteTree | DeleteFromWebdav
    download: DownloadFile | DownloadFromWebdav


def acervo_storage() -> AcervoStorage | None:
    config = studio_settings()
    root = config.acervo_dir.strip("/")
    if config.acervo_storage == "s3":
        client, bucket = storage_client(), settings().s3_bucket
        return AcervoStorage(root, ListFolder(client, bucket), ReadObject(client, bucket), UploadFile(client, bucket),
                             CreateFolder(client, bucket), MoveTree(client, bucket), DeleteTree(client, bucket),
                             DownloadFile(client, bucket))
    connection = webdav_connection()
    if connection is None:
        return None
    return AcervoStorage(root, ListWebdavFolder(connection), ReadWebdavFile(connection), UploadToWebdav(connection),
                         EnsureFolder(connection), MoveOnWebdav(connection), DeleteFromWebdav(connection),
                         DownloadFromWebdav(connection))


def acervo_describer() -> GenerateStructured:
    config = studio_settings()
    return GenerateStructured(config.anthropic_api_key, config.acervo_model, "low", 8000)


def search_trends() -> FetchSearchTrends:
    return FetchSearchTrends()


def news_headlines() -> FetchNewsHeadlines:
    return FetchNewsHeadlines()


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
