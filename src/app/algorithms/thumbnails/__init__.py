from app.algorithms.thumbnails.base import (Layer, ThumbnailAlgorithm, ThumbnailContext, ThumbnailLayout,
                                            ThumbnailMaterial, ThumbnailStep)
from app.algorithms.thumbnails.quadros.algorithm import QUADROS

THUMBNAIL_ALGORITHMS: dict[str, ThumbnailAlgorithm] = {algorithm.id: algorithm for algorithm in (QUADROS,)}


def get_thumbnail_algorithm(algorithm_id: str) -> ThumbnailAlgorithm:
    if algorithm_id not in THUMBNAIL_ALGORITHMS:
        raise LookupError(f"algoritmo de thumb desconhecido: {algorithm_id}")
    return THUMBNAIL_ALGORITHMS[algorithm_id]


__all__ = ["THUMBNAIL_ALGORITHMS", "Layer", "ThumbnailAlgorithm", "ThumbnailContext", "ThumbnailLayout",
           "ThumbnailMaterial", "ThumbnailStep", "get_thumbnail_algorithm"]
