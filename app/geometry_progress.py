"""Report completed dense-field queries without modifying their values."""


class ReportingVolumeDecoder:
    def __init__(self, decoder, notify):
        self.decoder = decoder
        self.notify = notify

    def __call__(self, latents, geo_decoder, **kwargs):
        resolution = kwargs.get('octree_resolution')
        if not isinstance(resolution, int) or resolution < 1:
            return self.decoder(latents, geo_decoder, **kwargs)
        total = (resolution + 1) ** 3
        completed = 0
        last_bucket = -1

        def measured(*args, **query_kwargs):
            nonlocal completed, last_bucket
            result = geo_decoder(*args, **query_kwargs)
            queries = query_kwargs.get('queries')
            if queries is not None:
                completed += queries.shape[-2]
                percent = min(100, completed * 100 // total)
                bucket = percent // 5
                if bucket > last_bucket:
                    last_bucket = bucket
                    self.notify(f'Extraindo volume: {percent}% dos pontos processados ({min(completed,total):,}/{total:,}).')
            return result

        result = self.decoder(latents, measured, **kwargs)
        self.notify('Campo volumétrico calculado; convertendo a superfície em triângulos…')
        return result
