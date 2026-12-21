"""Lecture de `landing/` dans S3. Le chargeur ne fait que lire : aucune écriture, aucune suppression."""

from __future__ import annotations

import boto3
from botocore.exceptions import ClientError

from .settings import LANDING_PREFIX, Settings


class Landing:
    def __init__(self, settings: Settings):
        session = boto3.Session(profile_name=settings.aws_profile, region_name=settings.aws_region)
        self._s3 = session.client("s3")
        self._bucket = settings.bucket

    def list_paths(self) -> list[str]:
        """Tous les objets de `landing/`, en chemins relatifs à `landing/`."""
        paths: list[str] = []
        paginator = self._s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self._bucket, Prefix=LANDING_PREFIX):
            for item in page.get("Contents", []):
                paths.append(item["Key"][len(LANDING_PREFIX):])
        return paths

    def read(self, path: str) -> bytes | None:
        """Contenu d'un fichier, ou None s'il n'existe pas."""
        try:
            response = self._s3.get_object(Bucket=self._bucket, Key=LANDING_PREFIX + path)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise
        return response["Body"].read()
