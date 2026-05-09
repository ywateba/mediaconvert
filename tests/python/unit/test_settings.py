import pytest
from pathlib import Path
from mediaconvert.settings import (
    PROFILE_NAME,
    REGION,
    ROLE_ARN,
    TEMPLATES_DIR,
    DEFAULT_SOURCE_FOLDER,
    DEFAULT_DEST_FOLDER,
    DEFAULT_JOB_TYPE,
    JOB_TYPES,
    DEFAULT_FILTERS,
    PRESETS,
    JOB_CATEGORIES,
)

def test_settings_constants():
    assert isinstance(PROFILE_NAME, str)
    assert isinstance(REGION, str)
    assert isinstance(ROLE_ARN, str)
    assert isinstance(TEMPLATES_DIR, Path)
    assert isinstance(DEFAULT_SOURCE_FOLDER, str)
    assert isinstance(DEFAULT_DEST_FOLDER, str)
    assert isinstance(DEFAULT_JOB_TYPE, str)

def test_job_types_consistency():
    assert DEFAULT_JOB_TYPE in JOB_TYPES
    for job_type in JOB_TYPES:
        assert job_type in DEFAULT_FILTERS
        assert job_type in PRESETS

def test_job_categories():
    for category, jobs in JOB_CATEGORIES.items():
        for job in jobs:
            assert job in JOB_TYPES
