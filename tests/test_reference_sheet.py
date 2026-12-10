import numpy as np
from PIL import Image,ImageDraw
import pytest
from app.reference_sheet import REFERENCE_ROLES, prepare_reference_sheet, validate_reference_roles

def test_sheet_contract_excludes_label_strip_and_preserves_named_cell_order(tmp_path,monkeypatch):
    import rembg
    monkeypatch.setattr(rembg,'new_session',lambda *a,**kw:object())
    monkeypatch.setattr(rembg,'remove',lambda image,**kw:image.convert('RGBA'))
    source=Image.new('RGB',(400,240));draw=ImageDraw.Draw(source);colors=[]
    for i in range(8):
        x=i%4*100;y=i//4*120;color=(20+i*25,70,100);colors.append(color)
        draw.rectangle((x,y,x+99,y+119),fill=color)
        draw.rectangle((x,y+103,x+99,y+119),fill=(255,0,255))
    path=tmp_path/'sheet.png';source.save(path);folder=tmp_path/'prepared'
    manifest=prepare_reference_sheet(path,folder)
    assert [v['role'] for v in manifest['views']]==['front','front_left','left','back_left','back','back_right','right','front_right']
    for view,color in zip(manifest['views'],colors):
        image=np.asarray(Image.open(folder/view['file']))
        assert tuple(image[256,256,:3])==color
        assert not ((image[:,:,0]==255)&(image[:,:,1]==0)&(image[:,:,2]==255)).any()
    assert sum(v['use']=='shape conditioning' for v in manifest['views'])==4
    roles=list(REFERENCE_ROLES)
    roles[0],roles[4]=roles[4],roles[0]
    alternative=tmp_path/'reordered'
    remapped=prepare_reference_sheet(path,alternative,roles=roles)
    assert remapped['source_roles']==roles
    assert tuple(np.asarray(Image.open(alternative/'back.png'))[256,256,:3])==colors[0]
    assert tuple(np.asarray(Image.open(alternative/'front.png'))[256,256,:3])==colors[4]

@pytest.mark.parametrize('invalid', [[], ['front']*8, ['front']+[None]*7, list(REFERENCE_ROLES[:-1])+['top']])
def test_reference_roles_must_be_permutation(invalid):
    with pytest.raises(ValueError):
        validate_reference_roles(invalid)

def test_request_rejects_duplicate_reference_roles():
    from pydantic import ValidationError
    from app.models3d import Reconstruction
    with pytest.raises(ValidationError):
        Reconstruction(asset_id='asset', engine='hunyuan-mv', reference_roles=['front']*8)
    assert Reconstruction(asset_id='asset',engine='hunyuan-mv').reference_roles is None


def test_bright_background_restores_connected_accessory_without_filling_gap_or_grid():
    from app.reference_sheet import refine_reference_alpha
    image=Image.new('RGB',(120,140),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((40,25,85,125),fill=(140,100,60))
    # A thin loop attached to the body must not become a filled background slab.
    draw.line([(42,110),(20,110),(20,10),(44,10),(44,25)],fill=(65,45,25),width=2)
    draw.line((0,0,0,139),fill=(100,100,100),width=1)
    alpha=np.zeros((140,120),dtype='uint8');alpha[25:126,40:86]=255
    result,report=refine_reference_alpha(image,alpha)
    assert report['uniform_bright_background'] and report['restored_pixels']>0
    assert result[12,20]==255 and result[55,30]==0 and result[:,0].max()==0
    textured=np.asarray(image).copy();textured[2,:,0]=np.arange(120)*2
    unchanged,report=refine_reference_alpha(Image.fromarray(textured),alpha)
    assert not report['uniform_bright_background'] and unchanged[12,20]==0


def test_sheet_restores_original_rgb_when_remover_zeroes_accessory(tmp_path,monkeypatch):
    import rembg
    monkeypatch.setattr(rembg,'new_session',lambda *a,**kw:object())
    def remove(image,**kw):
        out=np.zeros((image.height,image.width,4),dtype='uint8')
        out[20:80,40:70,:3]=np.asarray(image)[20:80,40:70];out[20:80,40:70,3]=255
        return Image.fromarray(out)
    monkeypatch.setattr(rembg,'remove',remove)
    source=Image.new('RGB',(400,240),'white');draw=ImageDraw.Draw(source)
    for i in range(8):
        x=i%4*100;y=i//4*120
        draw.rectangle((x+40,y+20,x+69,y+79),fill=(130,100,70))
        draw.line([(x+42,y+60),(x+20,y+60),(x+20,y+8)],fill=(80,50,30),width=2)
    path=tmp_path/'source.png';source.save(path);folder=tmp_path/'prepared';prepare_reference_sheet(path,folder)
    im=np.asarray(Image.open(folder/'front.png'));visible=im[:,:,3]>128
    assert ((im[:,:,:3]==[80,50,30]).all(axis=2)&visible).any()
    assert not ((im[:,:,:3]==0).all(axis=2)&visible).any()


def test_accessory_recovery_does_not_restore_ground_shadow():
    from app.reference_sheet import refine_reference_alpha
    image=Image.new('RGB',(160,180),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((60,30,100,155),fill=(150,110,60))
    draw.ellipse((25,148,135,166),fill=(180,180,180))
    # A narrow shadow stem starts above the ground band; most of its pixels
    # still belong to the broad shadow at the feet.
    draw.line([(100,80),(120,80),(120,155)],fill=(180,180,180),width=1)
    draw.line([(60,100),(30,100),(30,12)],fill=(60,40,20),width=2)
    alpha=np.zeros((180,160),dtype='uint8');alpha[30:156,60:101]=255
    result,report=refine_reference_alpha(image,alpha)
    assert result[20,30]==255 and result[160,40]==0
    assert report['rejected_ground_pixels']>0
