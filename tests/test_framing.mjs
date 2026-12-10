import test from 'node:test';
import assert from 'node:assert/strict';
import {fitBoxDistance} from '../web/framing.js';
import * as THREE from 'three';
import {ModelViewer} from '../web/viewer.js';

test('initial reset measures the current panel before fitting the camera',()=>{
  const object=new THREE.Mesh(new THREE.BoxGeometry(2,1,1));
  const camera=new THREE.PerspectiveCamera(35,1,.01,1000);
  const target=new THREE.Vector3();
  const viewer={object,camera,container:{clientWidth:350,clientHeight:480},renderer:{setSize(){}},
    controls:{target,update(){camera.lookAt(target);camera.updateMatrixWorld();}},resize:ModelViewer.prototype.resize};
  ModelViewer.prototype.reset.call(viewer);
  assert.equal(camera.aspect,350/480);
  for(const x of [-1,1])for(const y of [-.5,.5])for(const z of [-.5,.5]){
    const p=new THREE.Vector3(x,y,z).project(camera);
    assert(Math.abs(p.x)<1&&Math.abs(p.y)<1);
  }
});

test('wide props and tall characters remain entirely visible in narrow and wide viewports',()=>{
  const dot=(a,b)=>a.reduce((sum,v,i)=>sum+v*b[i],0);
  for(const [min,max] of [[[-1,0,-.4],[1,1,.4]],[[-.3,0,-.2],[.3,2,.2]]])for(const aspect of [.4,.7,1,2]){
    const frame=fitBoxDistance(min,max,aspect,35),tan=Math.tan(35*Math.PI/360);
    for(const x of [min[0],max[0]])for(const y of [min[1],max[1]])for(const z of [min[2],max[2]]){
      const p=[x,y,z].map((v,i)=>v-frame.center[i]),depth=frame.distance-dot(p,frame.direction);
      assert(depth>0);assert(Math.abs(dot(p,frame.right))/(depth*tan*aspect)<1);assert(Math.abs(dot(p,frame.up))/(depth*tan)<1);
    }
  }
});

test('invalid viewport and camera inputs are rejected',()=>{
  for(const aspect of [0,-1,NaN])assert.throws(()=>fitBoxDistance([0,0,0],[1,1,1],aspect));
});
