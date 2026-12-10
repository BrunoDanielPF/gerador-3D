import numpy as np
from app.components import component_candidates,confirm_spare_component


def test_spare_requires_vehicle_context_rear_position_and_compact_shape():
    alpha=np.full((512,512),255,np.uint8)
    car=dict(label='a car',score=.8,box=[80,150,430,460]);wheel=dict(label='a spare tire',score=.9,box=[200,270,310,380])
    assert component_candidates([car,wheel],'back',alpha)[0]['accepted']
    assert not component_candidates([wheel],'back',alpha)[0]['accepted']
    assert not component_candidates([car,wheel],'front',alpha)[0]['accepted']
    tail=dict(wheel,box=[220,230,265,405]);assert not component_candidates([car,tail],'back',alpha)[0]['accepted']


def test_whole_object_lock_and_combined_labels_are_not_trusted():
    alpha=np.full((512,512),255,np.uint8)
    records=component_candidates([dict(label='a lock',score=.9,box=[0,0,512,512]),dict(label='a boot',score=.8,box=[100,350,145,440]),dict(label='a spare tire tail',score=.9,box=[100,100,200,200])],'back',alpha)
    assert len(records)==2 and not records[0]['accepted'] and records[1]['accepted']


def test_three_rear_views_are_required_and_context_can_come_from_other_views():
    alpha={r:np.full((512,512),255,np.uint8) for r in ['back','back_left','back_right']}
    car=dict(label='a car',score=.8,box=[80,150,430,460]);wheel=dict(label='a spare tire',score=.9,box=[200,270,310,380])
    views={r:dict(raw=[dict(car,score=.21 if r=='back' else .8),wheel]) for r in alpha}
    selection,report=confirm_spare_component(views,alpha);assert selection and report['accepted']
    views['back']['raw']=[car];assert confirm_spare_component(views,alpha)[0] is None
    views['back']['raw']=[dict(car,score=.21),wheel];views['back_left']['raw']=[wheel]
    assert confirm_spare_component(views,alpha)[0] is None
