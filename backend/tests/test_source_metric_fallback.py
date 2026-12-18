from types import SimpleNamespace

from app.services.discovery_service import _source_metric, _video_metrics


def test_reads_youtube_api_statistics_nested_in_source_metadata():
    metadata = {
        "statistics": {
            "viewCount": "1026758",
            "likeCount": "27945",
            "commentCount": "18",
        }
    }
    video = SimpleNamespace(view_count=None, like_count=None, comment_count=None)

    assert _video_metrics(video, metadata) == {
        "views": 1026758,
        "likes": 27945,
        "comments": 18,
    }


def test_normalized_metrics_take_precedence_over_nested_statistics():
    metadata = {"statistics": {"viewCount": "1026758"}}
    video = SimpleNamespace(view_count=200, like_count=10, comment_count=3)

    assert _video_metrics(video, metadata) == {
        "views": 200,
        "likes": 10,
        "comments": 3,
    }


def test_reads_metrics_from_aggregated_source_records():
    metadata = {
        "source_records": [{
            "provider_name": "youtube",
            "source_metadata": {
                "statistics": {"viewCount": "1026758", "commentCount": "18"}
            },
        }]
    }

    assert _source_metric(metadata, "view_count", "viewCount") == 1026758
    assert _source_metric(metadata, "comment_count", "commentCount") == 18
