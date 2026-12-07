const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.resolve(__dirname,'../../../packaging/android/offline-shell.js'),'utf8')
    .split('// OFFLINE_ANIM_FIRST_LOAD_BEGIN')[1].split('// OFFLINE_ANIM_FIRST_LOAD_END')[0];
function Renderer() {}
Renderer.prototype.onImageRemoved = function () { this.texture=this.pictureTexture=null; };
function Helper() {}
Helper.prototype.onImageRemoved=function(){this.image.texture=null;};
function Model() {}
Model.prototype.animpicture_load=function(data){this.data=data;};
const pending=[],cache=new Map();
let refresh=0;
const page={stage:{},animIndex:0,groupAnim:{},pictureList:[],updateAnim(){refresh++;},updatePic(){refresh++;}};
const ctx={console,PictureRender:Renderer,AnimPictureModel:Model,AnimPictureViewControl:function(){},
    Tabikaeru:{PictureRenderHelper:Helper,getPictureTexture:pic=>cache.get(pic.id),loadPicture:pic=>new Promise(resolve=>pending.push(()=>{cache.set(pic.id,'texture'+pic.id);resolve();}))},
    core:{PageManage:{getInstance:()=>({getControl:()=>({view:{curPage:page}})})},ViewLayerType:{WindowLayer:0}}};
vm.runInNewContext(code,ctx);
(async()=>{
    const renderer=new Renderer();renderer.stage={};
    renderer.render({id:1});
    assert.equal(renderer.texture,undefined);
    pending.shift()();await Promise.resolve();
    assert.equal(renderer.texture,'texture1');
    renderer.render({id:2});renderer.render({id:3});
    pending.pop()();await Promise.resolve();
    pending.shift()();await Promise.resolve();
    assert.equal(renderer.texture,'texture3');
    renderer.render({id:4});renderer.onImageRemoved();
    pending.shift()();await Promise.resolve();
    assert.equal(renderer.texture,null);
    const helper=new Helper();helper.image={stage:{}};helper.data={id:5};helper.render();
    pending.shift()();await Promise.resolve();
    assert.equal(helper.image.texture,'texture5');
    const model=new Model(),data={pic_list:[{id:1}]};model.animpicture_load(data);
    assert.equal(page.data,data);assert.equal(refresh,2);
    console.log('Cold photo loading, stale requests, removed views and active animation page refresh passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
