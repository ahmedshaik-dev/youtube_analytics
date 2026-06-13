import sys; sys.path.insert(0, '..')
from data.youtube_data_api import classify_promotional

def test_classify_promotional_detects_sponsor():
    assert classify_promotional("Best #ad product review", ["#ad", "sponsored"]) is True

def test_classify_promotional_clean_title():
    assert classify_promotional("Top 10 songs of 2026", ["#ad", "sponsored"]) is False

def test_classify_promotional_case_insensitive():
    assert classify_promotional("SPONSORED content", ["sponsored"]) is True
