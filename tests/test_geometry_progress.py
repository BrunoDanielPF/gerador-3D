import numpy as np
import pytest
from app.geometry_progress import ReportingVolumeDecoder


def test_reports_only_successfully_completed_queries_and_preserves_values():
    messages = []
    values = np.arange(27).reshape(1, 27, 1)
    token = object()
    def decoder(latents, callback, **kwargs):
        assert latents is token and kwargs == {'octree_resolution': 2, 'num_chunks': 5}
        return np.concatenate([callback(queries=values[:, i:i+5], latents=latents) for i in range(0, 27, 5)], axis=1)
    result = ReportingVolumeDecoder(decoder, messages.append)(token, lambda queries, latents: queries*2, octree_resolution=2, num_chunks=5)
    np.testing.assert_array_equal(result, values*2)
    assert '18%' in messages[0] and '100%' in messages[-2]
    assert '27/27' in messages[-2]
    assert 'triângulos' in messages[-1]


def test_failed_query_is_not_reported_as_completed():
    messages = []
    def decoder(latents, callback, **kwargs):
        return callback(queries=np.zeros((1, 27, 3)))
    def fail(**kwargs):
        raise RuntimeError('failed query')
    with pytest.raises(RuntimeError, match='failed query'):
        ReportingVolumeDecoder(decoder, messages.append)(None, fail, octree_resolution=2)
    assert messages == []
