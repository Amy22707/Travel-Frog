const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
let source = fs.readFileSync(path.resolve(__dirname, '../../../packaging/android/offline-shell.js'), 'utf8');
source = source.slice(0, source.indexOf('    CalendarModel.prototype.req_luck_reward')) + '}());';
function Model() {}
Model.prototype.calendar_load = function () {};
function View() {}
View.prototype.childrenCreated = function () {};
function Scene() {}
Scene.prototype.onComplete = Scene.prototype.onSyncComplete = function () {};
let seconds = new Date(2026, 10, 6, 12).getTime()/1000;
let dot = 0;
const model = new Model();
model.data = {new_flag:[1,1,1,1,1,1,1],task_list:[{complete:true}],lucky_days:{7:101},st_days:{}};
model.getModel = () => ({getCreateDay: () => 100});
const scene = {view:{btnCalendar:{visible:false,includeInLayout:false}}};
let interval;
const context = {
    GameConfig:{loadComplete:true}, ChannelType:{Test:0}, ItemModel:function(){},
    CalendarModel:Model, CalendarView:View, RoleModel:function(){}, MainOutView:Scene,
    MainOutController:function(){},document:{addEventListener(){}},setInterval(fn){interval=fn;},
    core:{DebugConfig:{},Time:{getServerTime:()=>seconds},
          ModelManage:{getInstance:()=>({getModel:()=>model})},
          ViewLayerType:{SceneLayer:0}, PageManage:{getInstance:()=>({getControl:()=>scene})}},
    Tabikaeru:{RedotType:{REDOT_CALENDAR:1},RedotManager:{instance:()=>({setRedotValue(key,value){dot=value;}})}}
};
context.ItemModel.prototype.isShopItemBuyLimit = () => false;
vm.runInNewContext(source, context);
model.checkRedot();
assert.equal(dot,0);
assert.equal(scene.view.btnCalendar.visible,false);
seconds = new Date(2026,10,8,12).getTime()/1000;
interval();
assert.equal(dot,1);
assert.equal(scene.view.btnCalendar.visible,true);
scene.view.btnCalendar.visible=false;
new Scene().onSyncComplete();
assert.equal(scene.view.btnCalendar.visible,true);
model.data.lucky_days={};
interval();
assert.equal(dot,0);
assert.equal(scene.view.btnCalendar.visible,false);
model.data.st_days={7:28};
interval();
assert.equal(dot,1);
model.data.task_list[0].complete=false;
interval();
assert.equal(dot,0);
assert.equal(scene.view.btnCalendar.visible,true);
assert.equal(scene.view.btnCalendar.includeInLayout,true);
model.data.st_days={22:30};
interval();
assert.equal(dot,0);
assert.equal(scene.view.btnCalendar.visible,false);
console.log('Calendar entry remains visible for due, locked solar food without a red dot');
