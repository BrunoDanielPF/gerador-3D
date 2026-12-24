import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {fitBoxDistance} from './framing.js?v=1';

export class ModelViewer {
  constructor(container,{fixed=false}={}){
    this.fixed=fixed;
    this.container=container;this.scene=new THREE.Scene();
    this.renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});
    this.renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    this.renderer.outputColorSpace=THREE.SRGBColorSpace;
    this.renderer.toneMapping=THREE.ACESFilmicToneMapping;this.renderer.toneMappingExposure=1.4;
    container.append(this.renderer.domElement);
    this.camera=new THREE.PerspectiveCamera(35,1,.01,1000);this.camera.position.set(3,2.2,3);
    this.controls=new OrbitControls(this.camera,this.renderer.domElement);this.controls.enableDamping=true;this.controls.autoRotate=!fixed;this.controls.enabled=!fixed;this.controls.autoRotateSpeed=.8;
    this.scene.add(new THREE.HemisphereLight(0xffffff,0x556079,2.5));
    const key=new THREE.DirectionalLight(0xffefd9,3);key.position.set(4,6,3);this.scene.add(key);
    const fill=new THREE.DirectionalLight(0xafaaff,1.5);fill.position.set(-4,2,-3);this.scene.add(fill);
    this.grid=new THREE.GridHelper(6,30,0x51576b,0x292e40);this.grid.position.y=-.005;this.scene.add(this.grid);
    this.loader=new GLTFLoader();this.loadVersion=0;this.wire=false;
    this.observer=new ResizeObserver(()=>this.resize());this.observer.observe(container);this.resize();
    if(!fixed)this.renderer.setAnimationLoop(time=>{if(this.mixer)this.mixer.update(Math.min(.1,(time-(this.lastFrame??time))/1000));this.lastFrame=time;this.controls.update();this.renderer.render(this.scene,this.camera);});
  }
  resize(){const w=this.container.clientWidth,h=this.container.clientHeight;if(!w||!h)return;this.renderer.setSize(w,h,false);this.camera.aspect=w/h;if(this.referenceFov)this.camera.fov=THREE.MathUtils.radToDeg(2*Math.atan(Math.tan(THREE.MathUtils.degToRad(this.referenceFov)/2)/Math.min(1,w/h)));this.camera.updateProjectionMatrix();if(this.fixed)this.renderFrame();}
  renderFrame(){this.renderer.render(this.scene,this.camera);}
  originHeight(){this.camera.updateMatrixWorld();return (1-new THREE.Vector3(0,0,0).project(this.camera).y)*50;}
  referenceView(camera){this.referenceFov=camera.fov;this.camera.position.fromArray(camera.position);this.controls.target.fromArray(camera.target);this.camera.near=.01;this.camera.far=1000;this.controls.autoRotate=false;this.controls.update();this.resize();}
  reset(){if(!this.object)return;this.referenceFov=null;this.camera.fov=35;this.resize();const bounds=new THREE.Box3().setFromObject(this.object),center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3()).length();const frame=fitBoxDistance(bounds.min.toArray(),bounds.max.toArray(),this.camera.aspect,this.camera.fov);this.controls.target.copy(center);this.camera.position.copy(center).add(new THREE.Vector3(...frame.direction).multiplyScalar(frame.distance));this.camera.near=Math.max(.001,size/1000);this.camera.far=Math.max(100,size*20,frame.distance*2);this.camera.updateProjectionMatrix();this.controls.update();if(this.fixed)this.renderFrame();}
  setRaw(value){
    this.raw=value;
    this.object?.traverse(o=>{
      if(!o.isMesh||Array.isArray(o.material))return;
      if(value&&!o.studioMaterial){
        const m=o.material;
        o.studioMaterial=m;
        o.material=new THREE.MeshBasicMaterial({map:m.map,color:m.color,vertexColors:m.vertexColors,side:m.side,wireframe:this.wire,toneMapped:false,transparent:m.transparent,opacity:m.opacity,alphaTest:m.alphaTest});
      }else if(!value&&o.studioMaterial){
        o.material.dispose();
        o.material=o.studioMaterial;
        delete o.studioMaterial;
        o.material.wireframe=this.wire;
      }
    });
    if(this.fixed)this.renderFrame();
  }
  disposeObject(object){const textures=new Set(),materials=new Set();object.traverse(o=>{if(o.isMesh){if(o.studioMaterial){o.material.dispose();o.material=o.studioMaterial;}o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material]){materials.add(m);for(const value of Object.values(m))if(value?.isTexture)textures.add(value);}}});for(const texture of textures)texture.dispose();for(const material of materials)material.dispose();}
  async load(url){const version=++this.loadVersion;const gltf=await this.loader.loadAsync(url);if(version!==this.loadVersion){this.disposeObject(gltf.scene);return;}if(this.object){this.scene.remove(this.object);this.disposeObject(this.object);}this.mixer?.stopAllAction();this.mixer=null;this.object=gltf.scene;
    if(!this.fixed&&gltf.animations?.length){this.mixer=new THREE.AnimationMixer(this.object);this.mixer.clipAction(gltf.animations[0]).play();}
    this.object.traverse(o=>{if(o.isMesh){o.material.side=THREE.DoubleSide;o.material.wireframe=this.wire;}});this.scene.add(this.object);if(this.raw)this.setRaw(true);this.reset();if(this.fixed)this.renderFrame();}
  async inspectBounds(url){
    const {scene}=await this.loader.loadAsync(url);
    try {
      const bounds=new THREE.Box3().setFromObject(scene,true);
      return {min:bounds.min.toArray(),max:bounds.max.toArray()};
    } finally {this.disposeObject(scene);}
  }
  dispose(){
    this.mixer?.stopAllAction();this.mixer=null;this.loadVersion++;
    this.observer.disconnect();this.controls.dispose();this.renderer.setAnimationLoop(null);
    if(this.object)this.disposeObject(this.object);
    this.grid.geometry.dispose();
    for(const m of Array.isArray(this.grid.material)?this.grid.material:[this.grid.material])m.dispose();
    this.renderer.dispose();this.renderer.forceContextLoss();this.renderer.domElement.remove();
  }
  setWire(value){this.wire=value;if(this.object)this.object.traverse(o=>{if(o.isMesh)o.material.wireframe=value;});}
  setRotate(value){this.controls.autoRotate=value;}
}
