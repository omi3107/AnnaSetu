"""Private media bucket: presigned PUTs scoped to one key, size checks (data-model §5)."""

from typing import Any

from botocore.exceptions import ClientError

UPLOAD_EXPIRES_S = 300  # api.md §3: 5 min


class MediaStore:
    def __init__(self, s3_client: Any, *, bucket: str) -> None:
        self._s3 = s3_client
        self._bucket = bucket

    def presign_put(self, key: str, content_type: str) -> str:
        return self._s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": self._bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=UPLOAD_EXPIRES_S,
        )

    def size(self, key: str) -> int | None:
        """Bytes of an uploaded object, or None if it isn't there."""
        try:
            return int(self._s3.head_object(Bucket=self._bucket, Key=key)["ContentLength"])
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return None
            raise
