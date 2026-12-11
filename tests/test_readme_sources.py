import json
import pytest
from scripts.build_readme_images import comparison_report


def test_readme_comparison_cannot_mix_models_and_preserves_utf8(tmp_path):
    path=tmp_path/'report.json';path.write_text(json.dumps(dict(job='fisher',decision='Sem correção: aparência ambígua.',attempts=[]),ensure_ascii=False),encoding='utf-8')
    report=comparison_report(tmp_path/'fisher',path)
    assert report['attempts']==[] and report['decision']=='Sem correção: aparência ambígua.'
    with pytest.raises(ValueError,match='another model'):comparison_report(tmp_path/'capy',path)
    with pytest.raises(ValueError,match='same experiment'):comparison_report(tmp_path/'fisher',path,tmp_path/'other'/'comparison.jpg')
