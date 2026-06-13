import sys; sys.path.insert(0, '..')
from data.anchor import compute_anchor_score, classify_anchor_type

def test_score_zero_views_returns_zero():
    assert compute_anchor_score(views=0, subs_gained=0, revenue_early=0,
        revenue_late=0, engaged_views=0, traffic_sources=1, retention=0) == 0.0

def test_score_all_signals_max():
    score = compute_anchor_score(
        views=1000, subs_gained=100, revenue_early=10, revenue_late=8,
        engaged_views=800, traffic_sources=5, retention=95
    )
    assert 0 <= score <= 100

def test_score_is_float():
    score = compute_anchor_score(views=500, subs_gained=20, revenue_early=5,
        revenue_late=4, engaged_views=400, traffic_sources=3, retention=60)
    assert isinstance(score, float)

def test_classify_sub_magnet():
    assert classify_anchor_type(sub_rate=0.09, revenue_longevity=0.5,
        engaged_ratio=0.6, traffic_diversity=0.3, retention=0.5) == "Subscriber Magnet"

def test_classify_revenue_engine():
    assert classify_anchor_type(sub_rate=0.02, revenue_longevity=0.95,
        engaged_ratio=0.5, traffic_diversity=0.3, retention=0.5) == "Revenue Engine"
