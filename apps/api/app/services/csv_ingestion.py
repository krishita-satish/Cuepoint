"""Full-featured CSV Ingestion service: encoding detection, column auto-mapping, validation, deduplication & persistence."""
from __future__ import annotations

import csv
import io
from typing import Any

from app.core.config import get_settings
from app.schemas.signals import CsvImportSummary, CsvPreviewResponse, CsvRowError
from app.services.normalization import (
    canonicalize_url,
    compute_content_hash,
    detect_language,
    lexical_similarity,
    normalize_content,
    standardize_timestamp,
)
from app.services.storage import SignalStore, utc_now_iso

# Canonical field aliases for automatic column detection
FIELD_SYNONYMS: dict[str, list[str]] = {
    "content": [
        "content",
        "feedback",
        "feedback_text",
        "review",
        "review_text",
        "comment",
        "comment_text",
        "body",
        "text",
        "message",
        "observation",
        "complaint",
    ],
    "source_platform": ["source", "source_platform", "platform", "channel", "origin"],
    "original_url": ["url", "original_url", "link", "permalink", "source_url"],
    "timestamp": ["timestamp", "date", "published_at", "created_at", "observed_at", "review_date", "posted_at"],
    "author": ["author", "author_reference", "user", "username", "reviewer", "customer_id"],
    "brand": ["brand", "brand_name", "brand_reference", "company", "competitor"],
    "product": ["product", "product_name", "sku", "item", "product_reference"],
    "category": ["category", "product_category", "vertical", "segment", "department"],
    "rating": ["rating", "stars", "score", "review_rating"],
    "language": ["language", "lang", "locale"],
    "geography": ["geography", "geo", "country", "region", "market", "location", "city"],
    "source_record_id": ["id", "record_id", "source_record_id", "external_id", "review_id"],
}


def decode_csv_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """Decode CSV bytes safely across common encodings without silently dropping text."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8-replace"


def auto_detect_mapping(headers: list[str]) -> dict[str, str | None]:
    normalized_headers = {h.strip().lower().replace(" ", "_").replace("-", "_"): h for h in headers}
    mapping: dict[str, str | None] = {field: None for field in FIELD_SYNONYMS}

    for field, synonyms in FIELD_SYNONYMS.items():
        for syn in synonyms:
            if syn in normalized_headers:
                mapping[field] = normalized_headers[syn]
                break
        if mapping[field] is None:
            for norm_h, orig_h in normalized_headers.items():
                if any(syn in norm_h for syn in synonyms):
                    mapping[field] = orig_h
                    break

    # Fallback: if no content column matched, pick the first header
    if mapping["content"] is None and headers:
        mapping["content"] = headers[0]

    return mapping


def parse_csv_payload(raw_bytes: bytes) -> tuple[list[str], list[dict[str, str]], str]:
    settings = get_settings()
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded CSV file is empty.")
    if len(raw_bytes) > settings.csv_max_file_bytes:
        raise ValueError(
            f"CSV file ({len(raw_bytes)} bytes) exceeds maximum limit of {settings.csv_max_file_bytes} bytes."
        )

    text, encoding = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")

    headers = [h.strip() for h in reader.fieldnames if h is not None and h.strip()]
    if not headers:
        raise ValueError("CSV header row contains no valid column names.")

    rows: list[dict[str, str]] = []
    for idx, row in enumerate(reader, start=1):
        if idx > settings.csv_max_rows:
            raise ValueError(f"CSV exceeds maximum row limit of {settings.csv_max_rows} rows.")
        cleaned_row = {
            (k.strip() if k else ""): (v.strip() if isinstance(v, str) else "")
            for k, v in row.items()
            if k is not None
        }
        if any(cleaned_row.values()):
            rows.append(cleaned_row)

    return headers, rows, encoding


def _validate_and_prepare_rows(
    *,
    rows: list[dict[str, str]],
    mapping: dict[str, str | None],
    existing_hashes: dict[str, str],
    existing_observations: list[dict[str, Any]],
    near_dup_threshold: float,
) -> tuple[
    list[dict[str, Any]],
    list[CsvRowError],
    int,
    list[tuple[int, str, float]],
]:
    """Validate rows, filter exact duplicates, and flag near-duplicate candidates."""
    valid_records: list[dict[str, Any]] = []
    errors: list[CsvRowError] = []
    exact_duplicates = 0
    near_dup_candidates: list[tuple[int, str, float]] = []  # (valid_idx, matched_obs_id, score)

    content_col = mapping.get("content")
    if not content_col:
        raise ValueError("Column mapping must specify a 'content' (feedback/review text) column.")

    seen_in_file_hashes: set[str] = set()
    recent_pool: list[tuple[str, str]] = [
        (o["id"], o["normalized_content"]) for o in existing_observations[:250]
    ]

    for row_num, raw_row in enumerate(rows, start=2):  # Row 1 = header
        raw_content = raw_row.get(content_col, "").strip()
        if not raw_content:
            errors.append(
                CsvRowError(
                    row_number=row_num,
                    error_code="missing_content",
                    error_message=f"Required content column '{content_col}' is empty.",
                    raw_row=raw_row,
                )
            )
            continue

        norm_content = normalize_content(raw_content)
        if len(norm_content) < 3:
            errors.append(
                CsvRowError(
                    row_number=row_num,
                    error_code="content_too_short",
                    error_message="Normalized feedback text is shorter than 3 characters.",
                    raw_row=raw_row,
                )
            )
            continue

        # Validate optional timestamp
        ts_col = mapping.get("timestamp")
        raw_ts = raw_row.get(ts_col, "") if ts_col else ""
        published_at, ts_err = standardize_timestamp(raw_ts)
        if ts_err:
            errors.append(
                CsvRowError(
                    row_number=row_num,
                    error_code="invalid_timestamp",
                    error_message=ts_err,
                    raw_row=raw_row,
                )
            )
            continue

        # Validate optional URL
        url_col = mapping.get("original_url")
        raw_url = raw_row.get(url_col, "").strip() if url_col else ""
        canonical_url = None
        if raw_url:
            canonical_url = canonicalize_url(raw_url)
            if canonical_url is None:
                errors.append(
                    CsvRowError(
                        row_number=row_num,
                        error_code="invalid_url",
                        error_message=f"Invalid URL '{raw_url}' (must start with http:// or https://).",
                        raw_row=raw_row,
                    )
                )
                continue

        # Validate optional numeric rating
        rating_col = mapping.get("rating")
        raw_rating = raw_row.get(rating_col, "").strip() if rating_col else ""
        rating_val: float | None = None
        if raw_rating:
            try:
                rating_val = float(raw_rating)
                if rating_val < 0 or rating_val > 10:
                    raise ValueError("out of range")
            except ValueError:
                errors.append(
                    CsvRowError(
                        row_number=row_num,
                        error_code="invalid_rating",
                        error_message=f"Rating '{raw_rating}' must be a number between 0 and 10.",
                        raw_row=raw_row,
                    )
                )
                continue

        # Exact duplicate detection
        c_hash = compute_content_hash(norm_content)
        if c_hash in existing_hashes or c_hash in seen_in_file_hashes:
            exact_duplicates += 1
            continue
        seen_in_file_hashes.add(c_hash)

        # Near-duplicate candidate scan (does NOT discard distinct experiences)
        best_match_id: str | None = None
        best_sim = 0.0
        for existing_id, existing_text in recent_pool:
            sim = lexical_similarity(norm_content, existing_text)
            if sim >= near_dup_threshold and sim > best_sim:
                best_sim = sim
                best_match_id = existing_id

        lang_col = mapping.get("language")
        lang_hint = raw_row.get(lang_col, "") if lang_col else None
        detected_lang = detect_language(norm_content, hint=lang_hint)

        source_col = mapping.get("source_platform")
        source_name = (raw_row.get(source_col, "").strip() if source_col else "") or "CSV Upload"

        author_col = mapping.get("author")
        brand_col = mapping.get("brand")
        product_col = mapping.get("product")
        category_col = mapping.get("category")
        geo_col = mapping.get("geography")
        rec_id_col = mapping.get("source_record_id")

        valid_idx = len(valid_records)
        valid_records.append(
            {
                "row_number": row_num,
                "source_type": "csv_upload",
                "source_name": source_name,
                "source_record_id": (raw_row.get(rec_id_col, "").strip() or None) if rec_id_col else None,
                "original_url": raw_url or None,
                "canonical_url": canonical_url,
                "content": raw_content,
                "normalized_content": norm_content,
                "content_hash": c_hash,
                "language": detected_lang,
                "author_reference": (raw_row.get(author_col, "").strip() or None) if author_col else None,
                "published_at": published_at,
                "product_category": (raw_row.get(category_col, "").strip() or None) if category_col else None,
                "brand_reference": (raw_row.get(brand_col, "").strip() or None) if brand_col else None,
                "product_reference": (raw_row.get(product_col, "").strip() or None) if product_col else None,
                "geography": (raw_row.get(geo_col, "").strip() or None) if geo_col else None,
                "rating": rating_val,
                "metadata": {"csv_row_number": row_num, "raw_columns": raw_row},
            }
        )
        if best_match_id:
            near_dup_candidates.append((valid_idx, best_match_id, best_sim))

    return valid_records, errors, exact_duplicates, near_dup_candidates


def preview_csv_upload(
    *,
    store: SignalStore,
    tenant_id: str,
    filename: str,
    raw_bytes: bytes,
    override_mapping: dict[str, str | None] | None = None,
) -> CsvPreviewResponse:
    settings = get_settings()
    headers, rows, encoding = parse_csv_payload(raw_bytes)
    detected = auto_detect_mapping(headers)
    if override_mapping:
        for k, v in override_mapping.items():
            if k in detected:
                detected[k] = v or None

    existing_hashes = store.get_existing_hashes(tenant_id)
    existing_obs = store.list_observations(tenant_id, limit=250)
    valid_records, errors, exact_dups, near_dups = _validate_and_prepare_rows(
        rows=rows,
        mapping=detected,
        existing_hashes=existing_hashes,
        existing_observations=existing_obs,
        near_dup_threshold=settings.near_duplicate_threshold,
    )

    return CsvPreviewResponse(
        filename=filename,
        file_size_bytes=len(raw_bytes),
        encoding_used=encoding,
        total_rows=len(rows),
        headers=headers,
        detected_mapping=detected,
        preview_rows=rows[:10],
        valid_row_count=len(valid_records),
        invalid_row_count=len(errors),
        exact_duplicate_count=exact_dups,
        near_duplicate_candidate_count=len(near_dups),
        errors=errors[:100],
    )


def import_csv_upload(
    *,
    store: SignalStore,
    tenant_id: str,
    user_id: str,
    filename: str,
    raw_bytes: bytes,
    column_mapping: dict[str, str | None] | None = None,
    idempotency_key: str | None = None,
    near_duplicate_threshold: float | None = None,
) -> CsvImportSummary:
    settings = get_settings()
    threshold = near_duplicate_threshold if near_duplicate_threshold is not None else settings.near_duplicate_threshold
    headers, rows, encoding = parse_csv_payload(raw_bytes)
    mapping = auto_detect_mapping(headers)
    if column_mapping:
        for k, v in column_mapping.items():
            if k in mapping:
                mapping[k] = v or None

    job = store.create_job(
        tenant_id=tenant_id,
        job_type="csv_import",
        source_type="csv_upload",
        status="running",
        idempotency_key=idempotency_key,
        metadata={"filename": filename, "encoding": encoding},
    )

    existing_hashes = store.get_existing_hashes(tenant_id)
    existing_obs = store.list_observations(tenant_id, limit=250)
    valid_records, errors, exact_dups, near_dups = _validate_and_prepare_rows(
        rows=rows,
        mapping=mapping,
        existing_hashes=existing_hashes,
        existing_observations=existing_obs,
        near_dup_threshold=threshold,
    )

    now = utc_now_iso()
    final_status = (
        "completed_with_errors"
        if errors and valid_records
        else ("failed" if errors and not valid_records else "completed")
    )

    dataset = store.create_dataset(
        tenant_id=tenant_id,
        filename=filename,
        file_size_bytes=len(raw_bytes),
        column_mapping=mapping,
        total_rows=len(rows),
        imported_rows=len(valid_records),
        duplicate_rows_skipped=exact_dups,
        rejected_rows=len(errors),
        status=final_status,
    )

    inserted_ids: list[str] = []
    near_dup_map = {idx: (match_id, score) for idx, match_id, score in near_dups}
    recorded_near_dups = 0

    # Also detect within-batch near duplicates among newly imported rows
    new_pool: list[tuple[str, str]] = []

    for idx, rec in enumerate(valid_records):
        obs = store.insert_observation(
            {
                **rec,
                "tenant_id": tenant_id,
                "dataset_id": dataset["id"],
                "collected_at": now,
                "imported_at": now,
                "record_status": "IMPORTED",
                "ingestion_status": "normalized",
                "is_demo": False,
                "provenance": {
                    "origin": "csv_upload",
                    "dataset_id": dataset["id"],
                    "filename": filename,
                    "row_number": rec["row_number"],
                    "encoding": encoding,
                    "imported_by": user_id,
                    "imported_at": now,
                },
            }
        )
        obs_id = obs["id"]
        inserted_ids.append(obs_id)

        if idx in near_dup_map:
            matched_id, score = near_dup_map[idx]
            store.record_duplicate_candidate(
                tenant_id=tenant_id,
                source_observation_id=matched_id,
                candidate_observation_id=obs_id,
                match_type="near_lexical",
                similarity_score=score,
                threshold_used=threshold,
            )
            recorded_near_dups += 1
        else:
            for prev_id, prev_text in new_pool:
                sim = lexical_similarity(rec["normalized_content"], prev_text)
                if sim >= threshold:
                    store.record_duplicate_candidate(
                        tenant_id=tenant_id,
                        source_observation_id=prev_id,
                        candidate_observation_id=obs_id,
                        match_type="near_lexical",
                        similarity_score=sim,
                        threshold_used=threshold,
                    )
                    recorded_near_dups += 1
                    break

        new_pool.append((obs_id, rec["normalized_content"]))

    store.finish_job(
        tenant_id=tenant_id,
        job_id=job["id"],
        status=final_status,
        dataset_id=dataset["id"],
        retrieved_count=len(rows),
        imported_count=len(inserted_ids),
        duplicate_count=exact_dups,
        rejected_count=len(errors),
        error_message=f"{len(errors)} rows failed validation." if errors else None,
        errors=[e.model_dump() for e in errors],
    )

    return CsvImportSummary(
        dataset_id=dataset["id"],
        job_id=job["id"],
        filename=filename,
        status=final_status,
        total_rows=len(rows),
        imported_count=len(inserted_ids),
        exact_duplicate_count=exact_dups,
        near_duplicate_candidates=recorded_near_dups,
        rejected_count=len(errors),
        errors=errors,
        created_at=dataset["created_at"],
    )
