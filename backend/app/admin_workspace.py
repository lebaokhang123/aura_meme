"""Read-only Admin lists plus safe Admin Catalog upload, preview, and approval workflow."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import PurePosixPath
import re
from typing import Literal
from uuid import UUID, uuid4
import zipfile

from fastapi import APIRouter, Depends, Query, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, ValidationError, field_validator
from python_multipart import MultipartParser
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import parse_options_header
from sqlalchemy import case, delete, event, func, or_, select, text
from sqlalchemy.orm import undefer
from starlette.requests import ClientDisconnect

from app.admin_users import KHANG_DEV_ID, require_admin_mutation
from app.auth import CSRF_HEADER, ERRORS
from app.auth_schemas import ErrorResponse
from app.blog import build_search_filter, page_rows
from app.blog_schemas import Pagination, StrictInput
from app.comments import CommentResponse, comment_dto
from app.config import CatalogSettings
from app.inventory import catalog_png
from app.media import image_response, validate_image
from app.models import (
    AdminAuditLog,
    AssetItem,
    CaseDefinition,
    CaseLootRarity,
    CaseLootTable,
    CaseOpen,
    CasePoolItem,
    Comment,
    MediaUpload,
    Post,
    Profile,
    SubscriptionOrder,
    User,
    UserEquipment,
    UserInventory,
)
from app.permissions import require_role
from app.security import AuthError
from app.vault import RARITIES
from app.vault_runtime import schema_ready
from app.vault_v1_policy import EFFECT_KEYS

router = APIRouter(prefix='/api/v1/admin', tags=['Admin'])
ReviewStatus = Literal['pending', 'approved', 'rejected', 'unknown']
AssetKind = Literal['avatar', 'frame', 'icon', 'effect', 'background']
RarityCode = Literal['D', 'C', 'B', 'A', 'S']

FILENAME_PATTERN = re.compile(r'^([DCBAS])_(\d{6})_(\d+)\.(jpg|png)$', re.IGNORECASE)
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_SINGLE_IMAGE_BYTES = 5 * 1024 * 1024
MAX_ZIP_FILES = 50


class AdminComment(CommentResponse):
    status: Literal['visible', 'hidden', 'deleted']


class AdminCommentPage(BaseModel):
    items: list[AdminComment]
    pagination: Pagination


class AdminAsset(BaseModel):
    id: UUID
    slug: str
    display_name: str | None = Field(default=None, exclude_if=lambda value: value is None)
    effect_key: str | None = Field(default=None, exclude_if=lambda value: value is None)
    kind: AssetKind
    rarity: RarityCode
    active: bool
    review_status: ReviewStatus
    filename: str | None = None
    system_protected: bool = False
    pool_warnings: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)


class AdminAssetPage(BaseModel):
    items: list[AdminAsset]
    pagination: Pagination


class AdminAssetPermanentDeleteInput(StrictInput):
    confirm_text: str = Field(min_length=1, max_length=64)


class AdminAssetPermanentDeleteResponse(BaseModel):
    id: UUID
    deleted_at: datetime
    media_file_removed: bool = False
    pool_warnings: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)


class AdminAssetPatch(StrictInput):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    rarity: RarityCode | None = None
    action: Literal['approve', 'reject', 'archive'] | None = None

    @field_validator('display_name')
    @classmethod
    def nonblank_display_name(cls, value):
        if value is not None and (not value.strip() or '\x00' in value):
            raise ValueError('Display name must not be blank.')
        return value.strip() if isinstance(value, str) else value


class AdminAssetUploadResponse(BaseModel):
    uploaded_count: int
    items: list[AdminAsset]


class AdminOrder(BaseModel):
    id: UUID
    order_code: str
    tier: Literal['plus', 'prime']
    provider: str
    amount_vnd: int
    amount_vnd_formatted: str | None = None
    status: Literal['pending', 'success', 'failed', 'cancelled', 'expired']
    provider_txn_id: str | None = None
    created_at: datetime
    owner_username: str | None = None
    completed_at: datetime | None = None
    amount_usd_cents: int | None = None
    currency: str = 'USD'


class AdminOrderPage(BaseModel):
    items: list[AdminOrder]
    pagination: Pagination


def _admin_asset_dto(
    asset: AssetItem,
    *,
    include_display: bool = True,
    pool_warnings: list[str] | None = None,
) -> AdminAsset:
    rights = asset.source_rights if isinstance(asset.source_rights, dict) else {}
    rev = rights.get('review_status', 'unknown')
    if rev not in ('pending', 'approved', 'rejected'):
        rev = 'unknown'
    dname = getattr(asset, 'display_name', None) if include_display else None
    ekey = getattr(asset, 'effect_key', None) if include_display else None

    fn = rights.get('uploaded_filename') or rights.get('canonical_filename')
    if not fn:
        ext = 'png' if asset.kind == 'background' or asset.media_key.endswith('.png') else 'jpg'
        if asset.kind == 'background':
            fn = f"{asset.rarity}_background_{asset.effect_key or 'violet_base'}.{ext}"
        else:
            fn = f"{asset.rarity}_{asset.slug.replace('-', '_')}.{ext}"

    return AdminAsset(
        id=asset.id,
        slug=asset.slug,
        display_name=dname,
        effect_key=ekey,
        kind=asset.kind,
        rarity=asset.rarity,
        active=bool(asset.active),
        review_status=rev,
        filename=fn,
        system_protected=False,
        pool_warnings=list(pool_warnings or []),
    )


def parse_and_validate_meme_filename(filename: str) -> tuple[RarityCode, str, str, str]:
    """Validate filename standard <Rank>_<ddmmyy>_<stt>.<ext> (e.g., S_231126_01.jpg).

    Returns (rank, ddmmyy, stt, ext_lower).
    Raises AuthError(422) with a clear message naming the invalid file if invalid.
    """
    base_name = PurePosixPath(filename.replace('\\', '/')).name
    if not base_name or base_name != filename.replace('\\', '/').split('/')[-1]:
        raise AuthError(422, 'INVALID_FILENAME_FORMAT', f'Tên file không hợp lệ: {filename}. Quy chuẩn: <Rank>_<ddmmyy>_<stt>.jpg|.png (ví dụ: S_231126_01.jpg).')

    lower_name = base_name.lower()
    if lower_name.endswith('.gif') or lower_name.endswith('.svg') or lower_name.endswith('.webp') or lower_name.endswith('.exe'):
        raise AuthError(422, 'UNSUPPORTED_FILE_TYPE', f'Định dạng file không được phép ({base_name}). Chỉ chấp nhận file ảnh tĩnh .jpg, .png hoặc .zip chứa .jpg/.png.')

    m = FILENAME_PATTERN.fullmatch(base_name)
    if not m:
        raise AuthError(
            422,
            'INVALID_FILENAME_FORMAT',
            f'File "{base_name}" sai quy chuẩn đặt tên. Yêu cầu: <Rank>_<ddmmyy>_<stt>.jpg|.png (Rank thuộc D,C,B,A,S; ví dụ: S_231126_01.jpg).',
        )
    rank_raw, ddmmyy, stt, ext_raw = m.group(1).upper(), m.group(2), m.group(3), m.group(4).lower()
    try:
        datetime.strptime(ddmmyy, '%d%m%y')
    except ValueError:
        raise AuthError(
            422,
            'INVALID_FILENAME_DATE',
            f'File "{base_name}" có ngày tháng "{ddmmyy}" không hợp lệ theo định dạng ddmmyy (ví dụ: 231126 cho ngày 23/11/2026).',
        ) from None

    if not stt.isdigit() or int(stt) < 1 or len(stt) > 6:
        raise AuthError(
            422,
            'INVALID_FILENAME_SEQUENCE',
            f'File "{base_name}" có số thứ tự "{stt}" không hợp lệ (ví dụ: 01, 02).',
        )
    return rank_raw, ddmmyy, stt, ext_raw


def _validate_static_meme_bytes(filename: str, data: bytes, ext_lower: str) -> tuple[str, str]:
    """Validate magic bytes, Pillow decode, single frame, and SHA-256 hash."""
    if not 0 < len(data) <= MAX_SINGLE_IMAGE_BYTES:
        raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" vượt quá dung lượng tối đa 5MB hoặc rỗng.')
    expected_mime = 'image/jpeg' if ext_lower == 'jpg' else 'image/png'
    # Check magic bytes strictly against extension (no disguised GIF/WebP/EXE)
    if ext_lower == 'jpg' and not data.startswith(b'\xff\xd8\xff'):
        raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" có phần mở rộng .jpg nhưng nội dung thực tế không phải ảnh JPEG.')
    if ext_lower == 'png' and not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" có phần mở rộng .png nhưng nội dung thực tế không phải ảnh PNG.')
    try:
        validate_image(data, expected_mime)
        with Image.open(BytesIO(data)) as img:
            if getattr(img, 'n_frames', 1) != 1:
                raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" là ảnh động. Bảo Khố chỉ chấp nhận ảnh tĩnh .jpg hoặc .png.')
            img.load()
    except AuthError as e:
        msg = str(e.message or '')
        if 'corrupt' in msg.lower() or 'exceeds decoding limits' in msg.lower():
            raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" bị lỗi cấu trúc ảnh hoặc vượt giới hạn giải mã.') from None
        if 'truncated' in msg.lower() or 'trailing bytes' in msg.lower():
            raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" bị cắt cụt hoặc thừa byte dữ liệu.') from None
        if 'mime and signature' in msg.lower():
            raise AuthError(422, 'VALIDATION_ERROR', f'Định dạng và chữ ký ảnh của file "{filename}" không khớp.') from None
        if 'dimensions exceed' in msg.lower() or 'pixel budget' in msg.lower():
            raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" vượt quá giới hạn kích thước hoặc điểm ảnh.') from None
        raise
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        raise AuthError(422, 'VALIDATION_ERROR', f'File "{filename}" bị lỗi cấu trúc ảnh hoặc vượt giới hạn điểm ảnh.') from None
    return sha256(data).hexdigest(), expected_mime


def extract_upload_files(upload_filename: str, raw_bytes: bytes) -> list[tuple[str, RarityCode, str, str, str, bytes, str, str]]:
    """Extract and validate a single .jpg/.png or a .zip of .jpg/.png files.

    Returns list of (base_filename, rank, ddmmyy, stt, ext_lower, data, digest_hex, mime).
    """
    if not upload_filename or '\x00' in upload_filename:
        raise AuthError(422, 'VALIDATION_ERROR', 'Thiếu tên file tải lên.')
    if not 0 < len(raw_bytes) <= MAX_UPLOAD_BYTES:
        raise AuthError(422, 'VALIDATION_ERROR', 'Tổng dung lượng tải lên vượt quá giới hạn 15MB.')

    clean_upload_name = PurePosixPath(upload_filename.replace('\\', '/')).name
    if clean_upload_name.lower().endswith('.zip'):
        if not raw_bytes.startswith(b'PK\x03\x04'):
            raise AuthError(422, 'VALIDATION_ERROR', f'File "{clean_upload_name}" không phải gói nén ZIP hợp lệ.')
        results = []
        seen_hashes: set[str] = set()
        seen_names: set[str] = set()
        try:
            with zipfile.ZipFile(BytesIO(raw_bytes)) as zf:
                infos = zf.infolist()
                if not infos:
                    raise AuthError(422, 'VALIDATION_ERROR', 'File ZIP trống, không chứa ảnh Meme nào.')
                total_uncompressed = 0
                for info in infos:
                    name = info.filename
                    if info.is_dir() or name.startswith('__MACOSX/') or PurePosixPath(name).name.startswith('.'):
                        continue
                    if '\\' in name or ':' in name or name.startswith('/') or '..' in PurePosixPath(name).parts:
                        raise AuthError(422, 'ZIP_PATH_TRAVERSAL', f'Phát hiện đường dẫn không an toàn trong file ZIP: "{name}".')
                    base = PurePosixPath(name).name
                    if base.lower().endswith('.zip'):
                        raise AuthError(422, 'NESTED_ZIP_FORBIDDEN', f'Không cho phép chứa file ZIP lồng nhau ("{base}").')
                    if info.file_size <= 0 or info.file_size > MAX_SINGLE_IMAGE_BYTES:
                        raise AuthError(422, 'VALIDATION_ERROR', f'File "{base}" trong ZIP có kích thước không hợp lệ (tối đa 5MB/ảnh).')
                    total_uncompressed += info.file_size
                    if total_uncompressed > MAX_UPLOAD_BYTES * 2:
                        raise AuthError(422, 'VALIDATION_ERROR', 'Tổng dung lượng giải nén của file ZIP vượt quá ngưỡng an toàn.')
                    rank, ddmmyy, stt, ext_lower = parse_and_validate_meme_filename(base)
                    if base.lower() in seen_names:
                        raise AuthError(422, 'DUPLICATE_FILE_IN_BATCH', f'Trùng tên file "{base}" trong cùng gói ZIP.')
                    seen_names.add(base.lower())
                    file_bytes = zf.read(info)
                    digest_hex, mime = _validate_static_meme_bytes(base, file_bytes, ext_lower)
                    if digest_hex in seen_hashes:
                        raise AuthError(409, 'DUPLICATE_IMAGE_HASH', f'File "{base}" có nội dung ảnh trùng lặp với một file khác trong cùng gói ZIP.')
                    seen_hashes.add(digest_hex)
                    results.append((base, rank, ddmmyy, stt, ext_lower, file_bytes, digest_hex, mime))
                    if len(results) > MAX_ZIP_FILES:
                        raise AuthError(422, 'VALIDATION_ERROR', f'Mỗi gói ZIP chỉ được chứa tối đa {MAX_ZIP_FILES} ảnh.')
        except zipfile.BadZipFile:
            raise AuthError(422, 'VALIDATION_ERROR', 'File ZIP bị hỏng hoặc không đúng định dạng.') from None
        if not results:
            raise AuthError(422, 'VALIDATION_ERROR', 'File ZIP không chứa ảnh .jpg hoặc .png hợp lệ nào.')
        return results

    rank, ddmmyy, stt, ext_lower = parse_and_validate_meme_filename(clean_upload_name)
    digest_hex, mime = _validate_static_meme_bytes(clean_upload_name, raw_bytes, ext_lower)
    return [(clean_upload_name, rank, ddmmyy, stt, ext_lower, raw_bytes, digest_hex, mime)]


async def _receive_admin_upload_multipart(request: Request) -> tuple[str, bytes]:
    content_type = request.headers.get('content-type', '')
    if len(content_type) > 1024:
        raise AuthError(422, 'VALIDATION_ERROR', 'Multipart Content-Type too large.')
    kind, options = parse_options_header(content_type)
    boundary = options.get(b'boundary', b'')
    if kind != b'multipart/form-data' or not 1 <= len(boundary) <= 200:
        raise AuthError(422, 'VALIDATION_ERROR', 'Expected multipart/form-data with one file field.')

    payload, field, value = bytearray(), bytearray(), bytearray()
    headers: dict[bytes, bytes] = {}
    parts, header_bytes, total = 0, 0, 0
    finished = False
    filename = ''

    def on_part_begin():
        nonlocal parts
        parts += 1
        if parts > 1:
            raise AuthError(422, 'VALIDATION_ERROR', 'Chỉ được gửi 1 trường file trong mỗi lượt tải lên.')

    def header_data(target, data, start, end):
        nonlocal header_bytes
        header_bytes += end - start
        if header_bytes > 8192:
            raise AuthError(422, 'VALIDATION_ERROR', 'Multipart headers too large.')
        target.extend(data[start:end])

    def on_header_end():
        name = bytes(field).lower()
        headers[name] = bytes(value)
        field.clear()
        value.clear()

    def on_headers_finished():
        nonlocal filename
        disposition, attributes = parse_options_header(headers.get(b'content-disposition', b''))
        raw_fn = attributes.get(b'filename', b'')
        if disposition != b'form-data' or attributes.get(b'name') != b'file' or not raw_fn:
            raise AuthError(422, 'VALIDATION_ERROR', 'Thiếu trường file tải lên.')
        filename = raw_fn.decode('utf-8', errors='replace')

    def on_part_data(data, start, end):
        if len(payload) + end - start > MAX_UPLOAD_BYTES:
            raise AuthError(422, 'VALIDATION_ERROR', 'File tải lên vượt quá 15MB.')
        payload.extend(data[start:end])

    def on_end():
        nonlocal finished
        finished = True

    parser = MultipartParser(
        boundary,
        {
            'on_part_begin': on_part_begin,
            'on_header_field': lambda data, start, end: header_data(field, data, start, end),
            'on_header_value': lambda data, start, end: header_data(value, data, start, end),
            'on_header_end': on_header_end,
            'on_headers_finished': on_headers_finished,
            'on_part_data': on_part_data,
            'on_end': on_end,
        },
    )
    try:
        async for chunk in request.stream():
            for offset in range(0, len(chunk), 65536):
                piece = chunk[offset : offset + 65536]
                total += len(piece)
                parser.write(piece)
                if total - len(payload) > 128 * 1024:
                    raise AuthError(422, 'VALIDATION_ERROR', 'Multipart overhead too large.')
        parser.finalize()
    except (MultipartParseError, ClientDisconnect):
        raise AuthError(422, 'VALIDATION_ERROR', 'Dữ liệu multipart tải lên bị gián đoạn hoặc không hợp lệ.') from None
    if not finished or parts != 1:
        raise AuthError(422, 'VALIDATION_ERROR', 'Tải lên chưa hoàn tất.')
    return filename, bytes(payload)


@router.get('/comments', response_model=AdminCommentPage, operation_id='adminListComments', responses={s: ERRORS[s] for s in (401, 403, 422, 429, 500)})
def comments(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    status: Literal['visible', 'hidden', 'deleted'] | None = None,
    post_id: UUID | None = None,
    account=Depends(require_role('ADMIN')),
):
    if search is not None and '\x00' in search:
        raise AuthError(422, 'VALIDATION_ERROR', 'Invalid query text.')
    statement = (
        select(Comment, User, Profile)
        .join(User, User.id == Comment.author_id)
        .join(Profile, Profile.user_id == User.id)
        .join(Post, Post.id == Comment.post_id)
    )
    if (clause := build_search_filter(search, (Comment.body, Profile.display_name, Post.title), username_column=User.username)) is not None:
        statement = statement.where(clause)
    if status is not None:
        statement = statement.where(Comment.status == status)
    if post_id is not None:
        statement = statement.where(Comment.post_id == post_id)
    rows, pagination = page_rows(account.db, statement.order_by(Comment.created_at.desc(), Comment.id.desc()), page, page_size)
    return AdminCommentPage(items=[AdminComment(**comment_dto(*row).model_dump(), status=row[0].status) for row in rows], pagination=pagination)


@router.get('/assets', response_model=AdminAssetPage, operation_id='adminListAssets', responses={s: ERRORS[s] for s in (401, 403, 422, 429, 500)})
def assets(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    kind: AssetKind | None = None,
    rarity: RarityCode | None = None,
    active: bool | None = None,
    review_status: ReviewStatus | None = None,
    lifecycle_status: Literal['pending', 'active', 'archived', 'rejected'] | None = None,
    account=Depends(require_role('ADMIN')),
):
    if search is not None and '\x00' in search:
        raise AuthError(422, 'VALIDATION_ERROR', 'Invalid query text.')
    saved_review = AssetItem.source_rights['review_status'].astext
    reviewed = case((saved_review.in_(['pending', 'approved', 'rejected']), saved_review), else_='unknown')
    has_v1_cols = schema_ready(account.db)
    if has_v1_cols:
        statement = select(
            AssetItem.id,
            AssetItem.slug,
            AssetItem.display_name,
            AssetItem.effect_key,
            AssetItem.kind,
            AssetItem.rarity,
            AssetItem.active,
            reviewed.label('review_status'),
        ).where(AssetItem.deleted_at.is_(None))
        if search is not None:
            statement = statement.where(
                or_(
                    AssetItem.slug.icontains(search, autoescape=True),
                    AssetItem.display_name.icontains(search, autoescape=True),
                )
            )
    else:
        statement = select(
            AssetItem.id,
            AssetItem.slug,
            AssetItem.kind,
            AssetItem.rarity,
            AssetItem.active,
            reviewed.label('review_status'),
        ).where(AssetItem.deleted_at.is_(None))
        if search is not None:
            statement = statement.where(AssetItem.slug.icontains(search, autoescape=True))
    if kind is not None:
        statement = statement.where(AssetItem.kind == kind)
    if rarity is not None:
        statement = statement.where(AssetItem.rarity == rarity)
    if active is not None:
        statement = statement.where(AssetItem.active == active)
    if review_status is not None:
        statement = statement.where(reviewed == review_status)
    if lifecycle_status == 'pending':
        statement = statement.where(reviewed == 'pending')
    elif lifecycle_status == 'active':
        statement = statement.where(reviewed == 'approved', AssetItem.active.is_(True))
    elif lifecycle_status == 'archived':
        statement = statement.where(reviewed == 'approved', AssetItem.active.is_(False))
    elif lifecycle_status == 'rejected':
        statement = statement.where(reviewed == 'rejected')
    rows, pagination = page_rows(account.db, statement.order_by(AssetItem.created_at.desc(), AssetItem.slug, AssetItem.id), page, page_size)
    return AdminAssetPage(items=[AdminAsset(**row._mapping, system_protected=False) for row in rows], pagination=pagination)


@router.get(
    '/assets/{asset_id}/media',
    response_class=Response,
    operation_id='adminReadAssetImage',
    responses={
        200: {'content': {'image/png': {'schema': {'type': 'string', 'format': 'binary'}}}},
        **{s: ERRORS[s] for s in (401, 403, 422, 429, 500)},
        404: {'model': ErrorResponse},
    },
)
def admin_asset_image(asset_id: UUID, account=Depends(require_role('ADMIN'))):
    asset = account.db.scalar(select(AssetItem).where(AssetItem.id == asset_id).with_for_update(read=True))
    if asset is None or asset.deleted_at is not None or asset.kind == 'background':
        raise AuthError(404, 'NOT_FOUND', 'Asset image not available.')
    try:
        png_bytes = catalog_png(asset)
        return Response(
            png_bytes,
            media_type='image/png',
            headers={
                'Cache-Control': 'no-store',
                'X-Content-Type-Options': 'nosniff',
                'Content-Security-Policy': "default-src 'none'; sandbox",
            },
        )
    except (OSError, ValueError, ValidationError, AuthError):
        raise AuthError(404, 'NOT_FOUND', 'Asset image not available.') from None


@router.post(
    '/assets/upload',
    status_code=201,
    response_model=AdminAssetUploadResponse,
    operation_id='adminUploadAssets',
    responses=ERRORS,
    openapi_extra=CSRF_HEADER,
)
async def admin_upload_assets(request: Request, account=Depends(require_admin_mutation, scope='function')):
    upload_filename, raw_bytes = await _receive_admin_upload_multipart(request)
    extracted = extract_upload_files(upload_filename, raw_bytes)

    db = account.db
    now = request.app.state.auth.now()
    db.execute(text('LOCK TABLE asset_items IN SHARE ROW EXCLUSIVE MODE'))

    # Check duplicate hashes in DB before writing files
    for base_name, _, _, _, _, _, digest_hex, _ in extracted:
        existing_id = db.scalar(select(AssetItem.id).where(AssetItem.source_rights['sha256'].astext == digest_hex))
        if existing_id is not None:
            raise AuthError(409, 'DUPLICATE_IMAGE_HASH', f'Ảnh "{base_name}" đã tồn tại trong danh mục Bảo Khố.')

    root = CatalogSettings().catalog_storage_root
    root.mkdir(parents=True, exist_ok=True)

    created_items: list[AdminAsset] = []
    has_v1 = schema_ready(db)

    for base_name, rank, ddmmyy, stt, ext_lower, file_bytes, digest_hex, mime in extracted:
        storage_filename = f'{digest_hex}.{ext_lower}'
        target_path = root / storage_filename
        if not target_path.exists():
            target_path.write_bytes(file_bytes)

        asset_id = uuid4()
        display_name = f'{ddmmyy}_{stt}'
        base_slug = f'meme-{rank.lower()}-{ddmmyy}-{stt}'.lower()
        slug = base_slug
        if db.scalar(select(AssetItem.id).where(AssetItem.slug == slug)) is not None:
            slug = f'{base_slug}-{str(asset_id)[:8]}'

        evidence_seed = f'admin-upload:{account.user.id}:{asset_id}:{digest_hex}'.encode('utf-8')
        evidence_sha = sha256(evidence_seed).hexdigest()
        rights = {
            'source': 'Owner-collected internet memes; original source and author unverified',
            'author': 'Unidentified original meme creators',
            'license': 'LicenseRef-Owner-Private-Demo-Only',
            'attribution': 'Private demo only; Unidentified original meme creators; no rights verification',
            'review_status': 'pending',
            'name_review_status': 'pending',
            'sha256': digest_hex,
            'mime': mime,
            'uploaded_filename': base_name,
            'uploaded_by': str(account.user.id),
            'proof': {
                'basis': 'owner_private_demo',
                'source': 'Owner-collected internet memes; original source and author unverified',
                'license_id': 'LicenseRef-Owner-Private-Demo-Only',
                'license_url': f'aurameme://private-demo/owner-statement/{evidence_sha}',
                'artifact_sha256': digest_hex,
                'evidence_sha256': evidence_sha,
                'copyright_notice': 'Unidentified original meme creators; no rights verification',
            },
        }

        item = AssetItem(
            id=asset_id,
            slug=slug,
            kind='avatar',
            collection='admin-upload',
            rarity=rank,
            media_key=f'catalog/{storage_filename}',
            display_name=display_name,
            effect_key=None,
            source_rights=rights,
            active=False,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        db.flush()
        db.add(
            AdminAuditLog(
                id=uuid4(),
                actor_id=account.user.id,
                action='asset.upload',
                target_type='asset',
                target_id=str(item.id),
                before_json=None,
                after_json={
                    'slug': item.slug,
                    'display_name': display_name,
                    'kind': 'avatar',
                    'rarity': rank,
                    'review_status': 'pending',
                    'active': False,
                    'filename': base_name,
                },
                created_at=now,
            )
        )
        db.flush()
        created_items.append(_admin_asset_dto(item, include_display=has_v1))

    return AdminAssetUploadResponse(uploaded_count=len(created_items), items=created_items)


def _empty_bucket_warning(db, table_id: UUID, case_id: UUID) -> str | None:
    from app.catalog_rights import reviewed_source_rights_sql

    case_row = db.get(CaseDefinition, case_id)
    case_label = case_row.label if case_row else str(case_id)
    counts = dict(
        db.execute(
            select(CasePoolItem.rarity, func.count(CasePoolItem.asset_id))
            .join(AssetItem, AssetItem.id == CasePoolItem.asset_id)
            .where(
                CasePoolItem.loot_table_id == table_id,
                AssetItem.active.is_(True),
                AssetItem.deleted_at.is_(None),
                reviewed_source_rights_sql(AssetItem.source_rights, AssetItem.id),
            )
            .group_by(CasePoolItem.rarity)
        ).all()
    )
    empty_rars = [r for r in RARITIES if counts.get(r, 0) == 0]
    if not empty_rars:
        return None
    return (
        f"Rương '{case_label}' hiện chưa có vật phẩm hợp lệ ở bậc {', '.join(empty_rars)} "
        "nên tạm thời không thể mở cho đến khi bổ sung."
    )


def _clone_and_publish_table(
    db,
    table: CaseLootTable,
    now: datetime,
    *,
    exclude_asset_id: UUID | None = None,
    override_rarity: tuple[UUID, str] | None = None,
    include_item: tuple[UUID, str] | None = None,
) -> CaseLootTable:
    max_any_version = db.scalar(
        select(func.max(CaseLootTable.odds_version)).where(
            CaseLootTable.case_id == table.case_id,
            CaseLootTable.band_no == table.band_no,
        )
    ) or table.odds_version
    new_table = CaseLootTable(
        id=uuid4(),
        case_id=table.case_id,
        odds_version=max_any_version + 1,
        band_no=table.band_no,
        min_earned_xp=table.min_earned_xp,
        max_earned_xp=table.max_earned_xp,
        policy_id=table.policy_id,
        status='draft',
        active_from=now,
        created_at=now,
    )
    db.add(new_table)
    db.flush()
    for r_row in db.scalars(select(CaseLootRarity).where(CaseLootRarity.loot_table_id == table.id)):
        db.add(
            CaseLootRarity(
                loot_table_id=new_table.id,
                rarity=r_row.rarity,
                weight_bps=r_row.weight_bps,
            )
        )
    seen_ids: set[UUID] = set()
    for p_item in db.scalars(select(CasePoolItem).where(CasePoolItem.loot_table_id == table.id)):
        if exclude_asset_id is not None and p_item.asset_id == exclude_asset_id:
            continue
        rarity_val = override_rarity[1] if (override_rarity and p_item.asset_id == override_rarity[0]) else p_item.rarity
        db.add(
            CasePoolItem(
                loot_table_id=new_table.id,
                asset_id=p_item.asset_id,
                rarity=rarity_val,
                item_weight=p_item.item_weight,
            )
        )
        seen_ids.add(p_item.asset_id)
    if include_item is not None and include_item[0] not in seen_ids:
        db.add(
            CasePoolItem(
                loot_table_id=new_table.id,
                asset_id=include_item[0],
                rarity=include_item[1],
                item_weight=1,
            )
        )
    table.status = 'retired'
    db.flush()
    new_table.status = 'published'
    db.flush()
    return new_table


def _version_published_pool(
    db,
    asset: AssetItem,
    now: datetime,
    *,
    mode: Literal['remove', 'move_rarity', 'include'],
    new_rarity: str | None = None,
) -> list[str]:
    """Version active Vault loot tables cleanly without mutating immutable published history."""
    warnings: list[str] = []
    if mode in ('remove', 'move_rarity'):
        refs = list(
            db.execute(
                select(CasePoolItem, CaseLootTable)
                .join(CaseLootTable, CaseLootTable.id == CasePoolItem.loot_table_id)
                .where(CasePoolItem.asset_id == asset.id)
                .with_for_update()
            ).all()
        )
        for pool_ref, table in refs:
            if table.status == 'draft':
                if mode == 'remove':
                    db.delete(pool_ref)
                elif mode == 'move_rarity' and new_rarity is not None:
                    pool_ref.rarity = new_rarity
                continue
            if table.status != 'published':
                continue
            latest_version = db.scalar(
                select(func.max(CaseLootTable.odds_version)).where(
                    CaseLootTable.case_id == table.case_id,
                    CaseLootTable.band_no == table.band_no,
                    CaseLootTable.status == 'published',
                )
            )
            if table.odds_version != latest_version:
                continue
            new_table = _clone_and_publish_table(
                db,
                table,
                now,
                exclude_asset_id=asset.id if mode == 'remove' else None,
                override_rarity=(asset.id, new_rarity) if (mode == 'move_rarity' and new_rarity is not None) else None,
            )
            warn = _empty_bucket_warning(db, new_table.id, table.case_id)
            if warn:
                warnings.append(warn)
        return warnings

    # mode == 'include' (on approve/restore): add or return asset to active runtime case pool
    if asset.kind not in ('avatar', 'background'):
        return warnings
    prior_case_ids = list(
        db.scalars(
            select(CaseLootTable.case_id)
            .join(CasePoolItem, CasePoolItem.loot_table_id == CaseLootTable.id)
            .where(CasePoolItem.asset_id == asset.id)
            .distinct()
        )
    )
    active_runtime_case_ids = list(
        db.scalars(
            select(CaseDefinition.id).where(
                CaseDefinition.runtime_kind == asset.kind,
                CaseDefinition.status == 'active',
                CaseDefinition.cost_khi_van == 0,
            )
        )
    )
    target_case_ids = list(dict.fromkeys([*prior_case_ids, *active_runtime_case_ids]))
    if not target_case_ids:
        return warnings
    for cid in target_case_ids:
        latest_pub = db.scalar(
            select(CaseLootTable)
            .where(
                CaseLootTable.case_id == cid,
                CaseLootTable.status == 'published',
            )
            .order_by(CaseLootTable.odds_version.desc())
            .with_for_update()
            .limit(1)
        )
        if latest_pub is None:
            continue
        exists_in_latest = db.scalar(
            select(CasePoolItem.asset_id).where(
                CasePoolItem.loot_table_id == latest_pub.id,
                CasePoolItem.asset_id == asset.id,
            )
        )
        if exists_in_latest is not None:
            continue
        new_table = _clone_and_publish_table(
            db,
            latest_pub,
            now,
            include_item=(asset.id, asset.rarity),
        )
        warn = _empty_bucket_warning(db, new_table.id, cid)
        if warn:
            warnings.append(warn)
    return warnings


@router.patch(
    '/assets/{asset_id}',
    response_model=AdminAsset,
    operation_id='adminUpdateAsset',
    responses=ERRORS | {404: {'model': ErrorResponse}},
    openapi_extra=CSRF_HEADER,
)
def admin_update_asset(
    asset_id: UUID,
    payload: AdminAssetPatch,
    request: Request,
    account=Depends(require_admin_mutation, scope='function'),
):
    db = account.db
    has_v1 = schema_ready(db)
    stmt = select(AssetItem).where(AssetItem.id == asset_id).with_for_update().execution_options(populate_existing=True)
    if has_v1:
        stmt = stmt.options(undefer(AssetItem.display_name), undefer(AssetItem.effect_key))
    asset = db.scalar(stmt)
    if asset is None or asset.deleted_at is not None:
        raise AuthError(404, 'NOT_FOUND', 'Asset not found.')

    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise AuthError(422, 'VALIDATION_ERROR', 'At least one change is required.')

    now = request.app.state.auth.now()
    rights = dict(asset.source_rights or {})
    old_review = rights.get('review_status', 'unknown')
    before = {
        'display_name': getattr(asset, 'display_name', None) if has_v1 else asset.slug,
        'rarity': asset.rarity,
        'effect_key': getattr(asset, 'effect_key', None) if has_v1 else None,
        'review_status': old_review,
        'active': asset.active,
    }
    pool_warnings: list[str] = []

    if 'display_name' in values and values['display_name'] is not None:
        if has_v1:
            asset.display_name = values['display_name']
        else:
            asset.slug = values['display_name'].lower().replace('_', '-')

    if 'rarity' in values and values['rarity'] is not None and values['rarity'] != asset.rarity:
        new_rarity = values['rarity']
        asset.rarity = new_rarity
        if has_v1 and asset.kind == 'background':
            asset.effect_key = EFFECT_KEYS[RARITIES.index(new_rarity)]
        db.flush()
        pool_warnings.extend(_version_published_pool(db, asset, now, mode='move_rarity', new_rarity=new_rarity))

    action = values.get('action')
    audit_action = 'asset.update'
    if action == 'approve':
        if has_v1 and not (asset.display_name and asset.display_name.strip()):
            raise AuthError(409, 'INVALID_ASSET_METADATA', 'Vật phẩm phải có tên hiển thị hợp lệ trước khi duyệt hoặc khôi phục.')
        if not isinstance(rights, dict) or not rights.get('proof') or rights.get('rights_revoked') is True:
            raise AuthError(409, 'INVALID_SOURCE_RIGHTS', 'Vật phẩm chưa đáp ứng đủ điều kiện bản quyền để kích hoạt.')
        rights['review_status'] = 'approved'
        rights['name_review_status'] = 'approved'
        asset.source_rights = rights
        asset.active = True
        db.flush()
        audit_action = 'asset.restore' if (old_review == 'approved' and not before['active']) else 'asset.approve'
        from app.vault_privilege import grant_khang_dev_single_asset_if_eligible
        grant_khang_dev_single_asset_if_eligible(db, asset, now, actor_id=account.user.id)
        pool_warnings.extend(_version_published_pool(db, asset, now, mode='include'))
    elif action == 'reject':
        db.execute(delete(UserEquipment).where(UserEquipment.asset_id == asset.id))
        db.flush()
        pool_warnings.extend(_version_published_pool(db, asset, now, mode='remove'))
        rights['review_status'] = 'rejected'
        asset.source_rights = rights
        asset.active = False
        audit_action = 'asset.reject'
    elif action == 'archive':
        # Unequip all users first to satisfy aurameme_equipment_guard before setting active=False.
        db.execute(delete(UserEquipment).where(UserEquipment.asset_id == asset.id))
        db.flush()
        pool_warnings.extend(_version_published_pool(db, asset, now, mode='remove'))
        if old_review == 'approved':
            rights['review_status'] = 'approved'
        asset.source_rights = rights
        asset.active = False
        audit_action = 'asset.archive'

    asset.source_rights = dict(asset.source_rights or {}) | {'admin_managed': True}
    asset.updated_at = now
    db.flush()

    after = {
        'display_name': getattr(asset, 'display_name', None) if has_v1 else asset.slug,
        'rarity': asset.rarity,
        'effect_key': getattr(asset, 'effect_key', None) if has_v1 else None,
        'review_status': asset.source_rights.get('review_status', 'unknown'),
        'active': asset.active,
    }
    db.add(
        AdminAuditLog(
            id=uuid4(),
            actor_id=account.user.id,
            action=audit_action,
            target_type='asset',
            target_id=str(asset.id),
            before_json=before,
            after_json=after,
            created_at=now,
        )
    )
    db.flush()
    return _admin_asset_dto(asset, include_display=has_v1, pool_warnings=list(dict.fromkeys(pool_warnings)))


@router.delete(
    '/assets/{asset_id}',
    response_model=AdminAssetPermanentDeleteResponse,
    operation_id='adminPermanentDeleteAsset',
    responses=ERRORS | {404: {'model': ErrorResponse}},
    openapi_extra=CSRF_HEADER,
)
def admin_permanent_delete_asset(
    asset_id: UUID,
    payload: AdminAssetPermanentDeleteInput,
    request: Request,
    account=Depends(require_admin_mutation, scope='function'),
):
    if account.user.id != KHANG_DEV_ID:
        raise AuthError(403, 'FORBIDDEN', 'Chỉ Founder Khang Dev mới có quyền xóa vĩnh viễn vật phẩm.')

    if payload.confirm_text.strip() != 'XÓA VĨNH VIỄN':
        raise AuthError(422, 'VALIDATION_ERROR', 'Vui lòng nhập chính xác cụm từ xác nhận: XÓA VĨNH VIỄN.')

    db = account.db
    has_v1 = schema_ready(db)
    stmt = select(AssetItem).where(AssetItem.id == asset_id).with_for_update().execution_options(populate_existing=True)
    if has_v1:
        stmt = stmt.options(undefer(AssetItem.display_name), undefer(AssetItem.effect_key))
    asset = db.scalar(stmt)
    if asset is None or asset.deleted_at is not None:
        raise AuthError(404, 'NOT_FOUND', 'Asset not found.')

    rights = dict(asset.source_rights or {})
    if asset.active or rights.get('review_status') != 'approved':
        raise AuthError(409, 'ASSET_NOT_ARCHIVED', 'Chỉ có thể xóa vĩnh viễn vật phẩm đang ở trạng thái Ngừng lưu hành (Archived).')

    now = request.app.state.auth.now()
    before = {
        'display_name': getattr(asset, 'display_name', None) if has_v1 else asset.slug,
        'rarity': asset.rarity,
        'review_status': rights.get('review_status', 'unknown'),
        'active': asset.active,
        'deleted_at': None,
    }

    db.execute(delete(UserEquipment).where(UserEquipment.asset_id == asset.id))
    db.flush()
    pool_warnings = _version_published_pool(db, asset, now, mode='remove')

    asset.active = False
    asset.deleted_at = now
    asset.deleted_by = account.user.id
    asset.source_rights = dict(asset.source_rights or {}) | {'admin_managed': True}
    asset.updated_at = now
    db.flush()

    media_cleanup_scheduled = False
    if asset.collection == 'admin-upload':
        m = re.fullmatch(r'catalog/([a-f0-9]{64})\.(png|jpg|webp)', asset.media_key or '')
        if m:
            other_refs = db.scalar(
                select(func.count()).select_from(AssetItem).where(
                    AssetItem.media_key == asset.media_key,
                    AssetItem.id != asset.id,
                    AssetItem.deleted_at.is_(None),
                )
            )
            if other_refs == 0:
                candidate_path = CatalogSettings().catalog_storage_root / f'{m[1]}.{m[2]}'
                if candidate_path.is_file():
                    media_cleanup_scheduled = True

                    def _unlink_after_commit(_session, target=candidate_path):
                        try:
                            if target.is_file():
                                target.unlink()
                        except OSError:
                            pass

                    event.listen(db, 'after_commit', _unlink_after_commit, once=True)

    db.add(
        AdminAuditLog(
            id=uuid4(),
            actor_id=account.user.id,
            action='asset.permanent_delete',
            target_type='asset',
            target_id=str(asset.id),
            before_json=before,
            after_json={
                'active': False,
                'deleted_at': now.isoformat(),
                'deleted_by': str(account.user.id),
                'media_file_removed': media_cleanup_scheduled,
            },
            created_at=now,
        )
    )
    db.flush()
    return AdminAssetPermanentDeleteResponse(
        id=asset.id,
        deleted_at=now,
        media_file_removed=media_cleanup_scheduled,
        pool_warnings=list(dict.fromkeys(pool_warnings)),
    )


@router.get(
    '/posts/{post_id}/media',
    response_class=Response,
    operation_id='adminReadPostImage',
    responses={
        200: {'content': {mime: {'schema': {'type': 'string', 'format': 'binary'}} for mime in ('image/png', 'image/gif')}},
        **{s: ERRORS[s] for s in (401, 403, 422, 429, 500)},
        404: {'model': ErrorResponse},
    },
)
def post_image(post_id: UUID, still: bool = False, account=Depends(require_role('ADMIN'))):
    post = account.db.scalar(select(Post).where(Post.id == post_id).with_for_update(read=True))
    if post is None or post.status == 'deleted' or post.media_id is None:
        raise AuthError(404, 'NOT_FOUND', 'Image not available.')
    # Bind this privileged read to a post; unrelated private uploads remain inaccessible.
    media = account.db.scalar(
        select(MediaUpload)
        .where(MediaUpload.id == post.media_id, MediaUpload.owner_id == post.author_id, MediaUpload.status == 'ready')
        .with_for_update(read=True)
    )
    if media is None:
        raise AuthError(404, 'NOT_FOUND', 'Image not available.')
    return image_response(media, still=still)


@router.get('/orders', response_model=AdminOrderPage, operation_id='adminListOrders', responses={s: ERRORS[s] for s in (401, 403, 422, 429, 500)})
def orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Literal['pending', 'success', 'failed', 'cancelled', 'expired'] | None = None,
    search: str | None = Query(None, max_length=100),
    account=Depends(require_role('ADMIN')),
):
    if search is not None and '\x00' in search:
        raise AuthError(422, 'VALIDATION_ERROR', 'Invalid query text.')
    statement = select(SubscriptionOrder, User.username).join(User, User.id == SubscriptionOrder.user_id)
    if status is not None:
        statement = statement.where(SubscriptionOrder.status == status)
    if search:
        statement = statement.where(SubscriptionOrder.order_code.icontains(search, autoescape=True))
    rows, pagination = page_rows(
        account.db,
        statement.order_by(SubscriptionOrder.created_at.desc(), SubscriptionOrder.id.desc()),
        page,
        page_size,
    )
    try:
        return AdminOrderPage(
            items=[
                AdminOrder(
                    id=o.id,
                    order_code=o.order_code,
                    tier=o.tier,
                    provider=o.provider,
                    amount_vnd=o.amount_vnd,
                    amount_vnd_formatted=f'{o.amount_vnd:,} đ'.replace(',', '.'),
                    amount_usd_cents=o.amount_cents,
                    currency=o.currency,
                    owner_username=username,
                    status=o.status,
                    provider_txn_id=o.provider_txn_id,
                    created_at=o.created_at,
                    completed_at=o.completed_at,
                )
                for o, username in rows
            ],
            pagination=pagination,
        )
    except ValidationError as exc:
        raise AuthError(500, 'INTERNAL_ERROR', 'Invalid transaction data.') from exc


@router.get(
    '/orders/{order_id}/receipt.pdf',
    response_class=Response,
    operation_id='adminReadOrderReceiptPdf',
    responses={
        200: {'content': {'application/pdf': {'schema': {'type': 'string', 'format': 'binary'}}}},
        404: {'model': ErrorResponse},
        **{s: ERRORS[s] for s in (401, 403, 409, 422, 500)},
    },
)
def admin_read_order_receipt_pdf(
    order_id: UUID,
    download: bool = Query(False),
    format: Literal['pdf', 'png'] = 'pdf',
    account=Depends(require_role('ADMIN')),
):
    db = account.db
    order = db.scalar(select(SubscriptionOrder).where(SubscriptionOrder.id == order_id))
    if order is None:
        raise AuthError(404, 'NOT_FOUND', 'Order not found.')
    if order.status != 'success':
        raise AuthError(409, 'CONFLICT', 'Receipt is only available for successful orders.')

    owner_user = db.scalar(select(User).where(User.id == order.user_id))
    username = owner_user.username if owner_user else 'user'

    from app.receipt_pdf import generate_receipt_pdf_bytes

    order_dict = {
        'id': str(order.id),
        'order_code': order.order_code,
        'tier': order.tier,
        'provider': order.provider,
        'amount_vnd': order.amount_vnd,
        'amount_vnd_formatted': f'{order.amount_vnd:,} đ'.replace(',', '.'),
        'amount_usd_cents': order.amount_cents,
        'currency': order.currency,
        'status': order.status,
        'provider_txn_id': order.provider_txn_id,
        'created_at': order.created_at,
        'completed_at': order.completed_at,
        'duration_days': order.duration_days,
    }

    recent = list(db.scalars(
        select(SubscriptionOrder)
        .where(
            SubscriptionOrder.user_id == order.user_id,
            SubscriptionOrder.status == 'success',
            SubscriptionOrder.id != order.id,
        )
        .order_by(SubscriptionOrder.created_at.desc())
        .limit(10)
    ))
    recent_dicts = [
        {
            'order_code': r.order_code,
            'tier': r.tier,
            'provider': r.provider,
            'amount_vnd': r.amount_vnd,
            'amount_vnd_formatted': f'{r.amount_vnd:,} đ'.replace(',', '.'),
            'amount_usd_cents': r.amount_cents,
            'currency': r.currency,
            'status': r.status,
            'created_at': r.created_at,
            'completed_at': r.completed_at,
        }
        for r in recent
    ]

    pdf_bytes = generate_receipt_pdf_bytes(order_dict, username=username, recent_successful_orders=recent_dicts)
    if not pdf_bytes:
        raise AuthError(500, 'RENDER_ERROR', 'Unable to generate receipt PDF.')

    if format == 'png':
        from .receipt_pdf import generate_receipt_png_bytes
        png_bytes = generate_receipt_png_bytes(order_dict, username=username, recent_successful_orders=recent_dicts, dpi=180)
        if not png_bytes:
            raise AuthError(500, 'RENDER_ERROR', 'Unable to generate receipt PNG.')
        return Response(
            content=png_bytes,
            media_type='image/png',
            headers={
                'Cache-Control': 'no-store, must-revalidate',
                'X-Content-Type-Options': 'nosniff',
            },
        )

    disposition = f'attachment; filename="AuraMeme-Receipt-{order.order_code}.pdf"' if download else 'inline'
    return Response(
        content=pdf_bytes,
        media_type='application/pdf',
        headers={
            'Content-Disposition': disposition,
            'Cache-Control': 'no-store, must-revalidate',
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'SAMEORIGIN',
        },
    )
