from app.services.discovery_service import _video_identity_key, _balance_video_payloads


def test_youtube_watch_and_shorts_urls_share_identity():
    assert _video_identity_key("https://www.youtube.com/watch?v=IyArD4bqwlw") == _video_identity_key(
        "https://youtube.com/shorts/IyArD4bqwlw?feature=share"
    )


def test_tracking_parameters_do_not_create_duplicate_identity():
    assert _video_identity_key("https://example.com/video/1?utm_source=a") == _video_identity_key(
        "https://example.com/video/1?utm_source=b"
    )


def test_balancer_deduplicates_same_video_before_selection():
    duplicate = {
        "id": 141, "title": "same", "original_url": "https://www.youtube.com/watch?v=IyArD4bqwlw",
        "source_platform": "youtube", "published_at": "2026-12-10T00:00:00",
        "tags": ["shorts"], "source_metadata": {"is_short": True},
    }
    alternate_url = dict(duplicate, id=142, original_url="https://youtube.com/shorts/IyArD4bqwlw")
    selected, _ = _balance_video_payloads([duplicate, alternate_url], 30)
    assert len(selected) == 1
    assert selected[0]["id"] == 141
