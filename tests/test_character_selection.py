from app.character_selection import select_upper_character_heads


def test_upper_character_uses_multiview_support_without_choosing_large_car_face():
    small={'box':[190,70,310,180],'score':.21,'label':'head'}
    distractor={'box':[100,70,400,440],'score':.99,'label':'head'}
    views={str(i):[dict(small,score=.30),distractor] for i in range(4)}
    views['front']=[small,distractor];views['back']=[distractor]
    boxes={role:[90,40,420,450] for role in views}
    chosen,report=select_upper_character_heads(views,boxes)
    assert chosen['front'] is small and 'back' not in chosen
    assert report['views']['front']['weak_detection_supported']
    isolated,_=select_upper_character_heads({'front':[small,distractor]},boxes)
    assert not isolated


def test_upper_character_rejects_invalid_extents_and_large_lower_face():
    face={'box':[100,230,400,430],'score':.99,'label':'head'}
    chosen,_=select_upper_character_heads({'front':[face],'bad':[face]}, {'front':[90,40,420,450],'bad':[0,0,0,0]})
    assert not chosen
