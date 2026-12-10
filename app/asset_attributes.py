"""Load this generator's single-primitive GLBs without losing part IDs/tangents."""
import io,json,struct
from pathlib import Path
import numpy as np
import trimesh


def without_normal_map(source,destination):
    source=Path(source);destination=Path(destination)
    if source.resolve()==destination.resolve():raise ValueError('Use a separate normal-map control.')
    raw=source.read_bytes();size=struct.unpack_from('<I',raw,12)[0];tree=json.loads(raw[20:20+size]);binary_chunk=raw[20+size:]
    for material in tree.get('materials',[]):material.pop('normalTexture',None)
    body=json.dumps(tree,separators=(',',':')).encode();body+=b' '*(-len(body)%4)
    destination.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(body)+len(binary_chunk))+struct.pack('<II',len(body),0x4e4f534a)+body+binary_chunk)


def replace_base_color_texture(source,destination,image):
    """Append one PNG to an owned generator GLB, preserving every old accessor.

    Uses the same append-only approach as the project's blind-paint experiment.
    No mesh load/copy/export cycle is involved; existing part identities and
    normal/tangent buffers remain byte-for-byte intact.
    """
    source=Path(source);destination=Path(destination)
    if source.resolve()==destination.resolve():raise ValueError('Preserve the source GLB; use a separate destination.')
    raw=source.read_bytes();magic,version,length=struct.unpack_from('<4sII',raw)
    if magic!=b'glTF' or version!=2 or length!=len(raw):raise ValueError('Expected a complete GLB 2.0.')
    json_size,json_tag=struct.unpack_from('<II',raw,12)
    if json_tag!=0x4e4f534a:raise ValueError('Missing GLB JSON chunk.')
    tree=json.loads(raw[20:20+json_size]);offset=20+json_size;binary_size,binary_tag=struct.unpack_from('<II',raw,offset)
    if binary_tag!=0x004e4942 or offset+8+binary_size!=len(raw) or len(tree['buffers'])!=1 or len(tree['materials'])!=1:raise ValueError('Expected one embedded buffer and material.')
    original=raw[offset+8:];material=tree['materials'][0];texture=material['pbrMetallicRoughness']['baseColorTexture']['index'];image_id=tree['textures'][texture]['source']
    if 'normalTexture' in material and tree['textures'][material['normalTexture']['index']]['source']==image_id:raise ValueError('Albedo and normals cannot share the replaced image.')
    encoded=io.BytesIO();image.save(encoded,format='PNG');png=encoded.getvalue()
    tree['bufferViews'].append(dict(buffer=0,byteOffset=len(original),byteLength=len(png)))
    tree['images'][image_id]=dict(bufferView=len(tree['bufferViews'])-1,mimeType='image/png')
    binary=original+png+b'\0'*(-len(png)%4);tree['buffers'][0]['byteLength']=len(binary)
    body=json.dumps(tree,separators=(',',':')).encode();body+=b' '*(-len(body)%4)
    destination.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(body)+len(binary))+struct.pack('<II',len(body),0x4e4f534a)+body+struct.pack('<II',len(binary),0x004e4942)+binary)


def load_paint_mesh(path):
    path=Path(path);raw=path.read_bytes();json_size,json_tag=struct.unpack_from('<II',raw,12)
    if json_tag!=0x4e4f534a:raise ValueError('Expected a generator GLB JSON chunk.')
    tree=json.loads(raw[20:20+json_size]);primitives=[p for mesh in tree['meshes'] for p in mesh['primitives']]
    if len(primitives)!=1:raise ValueError('Paint experiments require one mesh primitive.')
    binary_header=20+json_size;binary_size,binary_tag=struct.unpack_from('<II',raw,binary_header)
    if binary_tag!=0x004e4942:raise ValueError('Expected an embedded GLB buffer.')
    binary=raw[binary_header+8:binary_header+8+binary_size]
    attributes=primitives[0]['attributes'];mesh=next(iter(trimesh.load(path,force='scene',process=False).geometry.values())).copy(include_cache=True)
    def read(name):
        accessor=tree['accessors'][attributes[name]];view=tree['bufferViews'][accessor['bufferView']]
        if view.get('buffer',0)!=0 or 'sparse' in accessor or accessor.get('normalized'):raise ValueError('Unsupported accessor layout.')
        dtype=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[accessor['componentType']]);width={'SCALAR':1,'VEC3':3,'VEC4':4}[accessor['type']]
        stride=view.get('byteStride',dtype.itemsize*width);offset=view.get('byteOffset',0)+accessor.get('byteOffset',0)
        return np.ndarray((accessor['count'],width),dtype=dtype,buffer=binary,offset=offset,strides=(stride,dtype.itemsize)).copy()
    positions=read('POSITION')
    if not np.array_equal(positions,np.asarray(mesh.vertices,dtype='float32')):raise ValueError('Vertex order does not match the exported accessor.')
    if 'NORMAL' in attributes:mesh.vertex_normals=read('NORMAL')
    if '_PART_ID' in attributes:
        ids=read('_PART_ID')
        if len(ids)!=len(mesh.vertices) or not np.isfinite(ids).all() or np.any(ids<0) or np.any(ids!=np.rint(ids)):raise ValueError('Invalid exported part IDs.')
        mesh.vertex_attributes['_PART_ID']=ids
    if 'TANGENT' in attributes:mesh.vertex_attributes['_TANGENT']=read('TANGENT')
    return mesh
