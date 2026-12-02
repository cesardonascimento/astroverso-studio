from app.dependencies import upload_file
from app.services.thumbnails.channel_style import ImageUpload, image_extension


class StoreRequestImage:
    def execute(self, thumbnail_id: int, image: ImageUpload) -> str:
        extension = image_extension(image)
        return upload_file().execute(image.file, f"thumbnails/{thumbnail_id}/reference.{extension}",
                                     image.content_type)
