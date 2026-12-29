from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/oss", tags=["OSS"])


@router.get("/presign")
async def presign(filename: str = ""):
    return {
        "uploadUrl": f"https://example-oss.oss-cn-beijing.aliyuncs.com/{filename}",
        "contentType": "image/jpeg",
        "accessUrl": f"https://example-oss.oss-cn-beijing.aliyuncs.com/{filename}",
    }